"""离线知识索引完整流水线：支持同步与异步后台大 PDF 分批解析、页级进度回调与事务入库。"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

from huida.config import Settings
from huida.db.repository import DatabaseRepository
from huida.ingestion.chunker import ChunkStrategy, chunk_pages
from huida.ingestion.parser import ParseEngine, parse_document
from huida.providers.embedding import EmbeddingProvider
from huida.providers.llm import LLMProvider
from huida.providers.ocr import PageOCREngine, build_ocr_provider

logger = logging.getLogger(__name__)


class IngestionPipeline:
    """封装单文档离线入库全流程，支持同步执行与后台异步分批入库。"""

    def __init__(
        self,
        settings: Settings,
        repo: DatabaseRepository,
        embedding_provider: EmbeddingProvider | None = None,
        ocr_provider: PageOCREngine | None = None,
        llm_provider: LLMProvider | None = None,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.embedding_provider = embedding_provider or EmbeddingProvider(settings)
        self.ocr_provider = ocr_provider
        self.llm_provider = llm_provider

    def create_pending_document(
        self,
        *,
        file_path: Path,
        kb_id: int,
        filename: str | None = None,
        parse_engine: ParseEngine = "smart_auto",
        chunk_strategy: ChunkStrategy = "parent_child",
        storage_path: str = "",
        security_level: int = 1,
        source_url: str = "",
    ) -> dict[str, Any]:
        """异步入库第 1 步：秒级创建文档记录并返回 document_id，避免大 PDF 上传超时。"""
        display_name = filename or file_path.name
        file_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()
        return self.repo.create_document(
            kb_id=kb_id,
            filename=display_name,
            file_hash=file_hash,
            parse_engine=parse_engine,
            chunk_strategy=chunk_strategy,
            storage_path=storage_path,
            security_level=security_level,
            source_url=source_url,
        )

    def process_document(
        self,
        *,
        doc_id: int,
        kb_id: int,
        file_path: Path,
        filename: str,
        parse_engine: ParseEngine = "smart_auto",
        chunk_strategy: ChunkStrategy = "parent_child",
        max_pages: int | None = None,
        batch_size: int = 8,
    ) -> dict[str, Any]:
        """执行实际解析、分块、向量化与入库，每批解析完实时回写 processed_pages / ocr_pages 进度。"""
        try:
            ocr = self.ocr_provider
            if parse_engine in {"vision_ocr", "smart_auto"} and ocr is None:
                ocr = build_ocr_provider(self.settings)

            def _on_progress(processed: int, total: int, ocr_pages: int) -> None:
                self.repo.update_document_status(
                    doc_id=doc_id,
                    status="processing",
                    page_count=total,
                    processed_pages=processed,
                    ocr_pages=ocr_pages,
                )

            pages = parse_document(
                file_path=file_path,
                parse_engine=parse_engine,
                ocr_provider=ocr,
                max_pages=max_pages,
                batch_size=batch_size,
                on_progress=_on_progress,
            )
            ocr_pages_count = sum(1 for p in pages if p.used_ocr)
            full_markdown = "\n\n".join(
                f"<!-- Page {p.page_no} -->\n{p.markdown}" for p in pages if p.markdown.strip()
            )

            self.repo.update_document_status(
                doc_id=doc_id,
                status="indexing",
                page_count=len(pages),
                processed_pages=len(pages),
                ocr_pages=ocr_pages_count,
                parsed_markdown=full_markdown,
            )

            llm = self.llm_provider
            if chunk_strategy == "contextual" and llm is None:
                llm = LLMProvider(self.settings)

            chunk_result = chunk_pages(
                pages=pages,
                strategy=chunk_strategy,
                recursive_chunk_size=self.settings.recursive_chunk_size,
                recursive_chunk_overlap=self.settings.recursive_chunk_overlap,
                parent_chunk_size=self.settings.parent_chunk_size,
                child_chunk_size=self.settings.child_chunk_size,
                child_chunk_overlap=self.settings.child_chunk_overlap,
                doc_title=filename,
                llm_provider=llm,
            )

            parent_count = 0
            child_count = 0
            if chunk_result.children:
                search_texts = [c.search_text for c in chunk_result.children]
                embeddings = self.embedding_provider.embed_texts(search_texts)

                parent_rows = [
                    {
                        "heading_path": p.heading_path,
                        "page_start": p.page_start,
                        "page_end": p.page_end,
                        "content": p.content,
                    }
                    for p in chunk_result.parents
                ]
                child_rows = [
                    {
                        "parent_idx": c.parent_idx,
                        "page_no": c.page_no,
                        "heading_path": c.heading_path,
                        "content": c.content,
                        "contextual_prefix": c.contextual_prefix,
                        "search_text": c.search_text,
                        "embedding": vec,
                    }
                    for c, vec in zip(chunk_result.children, embeddings, strict=True)
                ]
                parent_count, child_count = self.repo.insert_chunks_batch(
                    doc_id=doc_id,
                    kb_id=kb_id,
                    parents=parent_rows,
                    children=child_rows,
                )

            self.repo.update_document_status(
                doc_id=doc_id,
                status="completed",
                page_count=len(pages),
                processed_pages=len(pages),
                ocr_pages=ocr_pages_count,
                parsed_markdown=full_markdown,
            )
            return {
                "document_id": doc_id,
                "kb_id": kb_id,
                "filename": filename,
                "page_count": len(pages),
                "processed_pages": len(pages),
                "ocr_pages": ocr_pages_count,
                "parse_engine": parse_engine,
                "chunk_strategy": chunk_strategy,
                "parent_count": parent_count,
                "child_count": child_count,
                "status": "completed",
            }
        except Exception as exc:
            logger.exception("Document ingestion failed for doc_id=%s", doc_id)
            self.repo.update_document_status(
                doc_id=doc_id,
                status="failed",
                error_message=str(exc),
            )
            raise

    def ingest_file(
        self,
        *,
        file_path: Path,
        kb_id: int,
        filename: str | None = None,
        parse_engine: ParseEngine = "smart_auto",
        chunk_strategy: ChunkStrategy = "parent_child",
        max_pages: int | None = None,
        batch_size: int = 8,
        storage_path: str = "",
        security_level: int = 1,
        source_url: str = "",
    ) -> dict[str, Any]:
        """同步全流程入库接口。"""
        display_name = filename or file_path.name
        doc_record = self.create_pending_document(
            file_path=file_path,
            kb_id=kb_id,
            filename=display_name,
            parse_engine=parse_engine,
            chunk_strategy=chunk_strategy,
            storage_path=storage_path,
            security_level=security_level,
            source_url=source_url,
        )
        return self.process_document(
            doc_id=int(doc_record["id"]),
            kb_id=kb_id,
            file_path=file_path,
            filename=display_name,
            parse_engine=parse_engine,
            chunk_strategy=chunk_strategy,
            max_pages=max_pages,
            batch_size=batch_size,
        )
