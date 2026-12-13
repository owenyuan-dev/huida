"""多粒度文本分块策略实现：递归字符分块（E0/E1）、Markdown 父子块（E2–E4）及 Contextual Retrieval（E5）。"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Literal

from huida.ingestion.parser import ParsedPage
from huida.providers.llm import LLMProvider

ChunkStrategy = Literal["recursive", "parent_child", "contextual"]

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
MD_TABLE_SEP_RE = re.compile(r"^\|(?:\s*:?-{2,}:?\s*\|)+\s*$")
SEPARATORS = ["\n\n", "\n", "。", "！", "？", "；", ". ", " ", ""]


@dataclass
class ParentChunkDraft:
    heading_path: str
    page_start: int
    page_end: int
    content: str


@dataclass
class ChildChunkDraft:
    parent_idx: int
    page_no: int
    heading_path: str
    content: str
    contextual_prefix: str = ""

    @property
    def search_text(self) -> str:
        parts = [p for p in (self.heading_path, self.contextual_prefix, self.content) if p.strip()]
        return "\n".join(parts)


@dataclass
class ChunkingResult:
    parents: list[ParentChunkDraft] = field(default_factory=list)
    children: list[ChildChunkDraft] = field(default_factory=list)


def recursive_split_text(
    text: str,
    chunk_size: int = 600,
    chunk_overlap: int = 100,
    separators: list[str] | None = None,
) -> list[str]:
    """按段落→换行→中文句末标点→字符层级递归切分，并保留滑动重叠。"""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    seps = separators if separators is not None else SEPARATORS
    chunks: list[str] = []
    _split_recursive(cleaned, chunk_size, chunk_overlap, seps, chunks)
    return [c.strip() for c in chunks if c.strip()]


def _split_recursive(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
    separators: list[str],
    out: list[str],
) -> None:
    if len(text) <= chunk_size:
        out.append(text)
        return

    sep = ""
    remaining_seps: list[str] = []
    for idx, candidate in enumerate(separators):
        if candidate == "" or candidate in text:
            sep = candidate
            remaining_seps = separators[idx + 1 :]
            break

    if sep == "":
        step = max(1, chunk_size - chunk_overlap)
        for i in range(0, len(text), step):
            piece = text[i : i + chunk_size]
            if piece.strip():
                out.append(piece)
            if i + chunk_size >= len(text):
                break
        return

    raw_parts = text.split(sep)
    pieces = [
        (part + sep if idx < len(raw_parts) - 1 else part)
        for idx, part in enumerate(raw_parts)
        if part
    ]

    buffer = ""
    for piece in pieces:
        if len(piece) > chunk_size:
            if buffer.strip():
                out.append(buffer.strip())
                buffer = ""
            _split_recursive(piece, chunk_size, chunk_overlap, remaining_seps, out)
            continue

        if len(buffer) + len(piece) <= chunk_size:
            buffer += piece
        else:
            if buffer.strip():
                out.append(buffer.strip())
            overlap_tail = buffer[-chunk_overlap:] if chunk_overlap > 0 else ""
            buffer = overlap_tail + piece

    if buffer.strip():
        out.append(buffer.strip())


def chunk_pages(
    pages: list[ParsedPage],
    strategy: ChunkStrategy = "parent_child",
    *,
    recursive_chunk_size: int = 600,
    recursive_chunk_overlap: int = 100,
    parent_chunk_size: int = 1200,
    child_chunk_size: int = 350,
    child_chunk_overlap: int = 60,
    doc_title: str = "",
    llm_provider: LLMProvider | None = None,
) -> ChunkingResult:
    """统一分块入口：支持 recursive / parent_child / contextual 三种实验策略。"""
    if strategy == "recursive":
        return _chunk_recursive_pages(
            pages=pages,
            chunk_size=recursive_chunk_size,
            chunk_overlap=recursive_chunk_overlap,
        )

    result = _chunk_markdown_parent_child(
        pages=pages,
        parent_chunk_size=parent_chunk_size,
        child_chunk_size=child_chunk_size,
        child_chunk_overlap=child_chunk_overlap,
    )
    if strategy == "contextual" and llm_provider is not None:
        _enrich_contextual_prefixes(
            result=result,
            doc_title=doc_title,
            llm_provider=llm_provider,
        )
    return result


def _chunk_recursive_pages(
    pages: list[ParsedPage],
    chunk_size: int,
    chunk_overlap: int,
) -> ChunkingResult:
    """E0/E1 递归分块基线：每块父子同构（parent == child），便于在同一表结构下公平消融。"""
    res = ChunkingResult()
    for page in pages:
        if not page.markdown.strip():
            continue
        pieces = recursive_split_text(
            page.markdown,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        for piece in pieces:
            parent_idx = len(res.parents)
            res.parents.append(
                ParentChunkDraft(
                    heading_path="",
                    page_start=page.page_no,
                    page_end=page.page_no,
                    content=piece,
                )
            )
            res.children.append(
                ChildChunkDraft(
                    parent_idx=parent_idx,
                    page_no=page.page_no,
                    heading_path="",
                    content=piece,
                )
            )
    return res


def _chunk_markdown_parent_child(
    pages: list[ParsedPage],
    parent_chunk_size: int,
    child_chunk_size: int,
    child_chunk_overlap: int,
) -> ChunkingResult:
    """E2–E4 结构化父子分块：按 Markdown 标题维护层级路径，大块作父块保语义，小块作子块提召回精度。"""
    heading_stack: list[tuple[int, str]] = []
    sections: list[tuple[str, int, int, list[tuple[int, str]]]] = []

    current_heading = ""
    current_lines: list[tuple[int, str]] = []

    def _flush_section() -> None:
        nonlocal current_lines
        if not current_lines:
            return
        # 若该节仅包含空行和标题行（例如一级标题下紧跟二级标题），不单独切为孤立无效片段
        has_body = any(
            line.strip() and not HEADING_RE.match(line.strip()) for _, line in current_lines
        )
        if has_body:
            p_start = current_lines[0][0]
            p_end = current_lines[-1][0]
            sections.append((current_heading, p_start, p_end, list(current_lines)))
        current_lines = []

    for page in pages:
        if not page.markdown.strip():
            continue
        for raw_line in page.markdown.splitlines():
            match = HEADING_RE.match(raw_line.strip())
            if match:
                _flush_section()
                level = len(match.group(1))
                title = match.group(2).strip()
                while heading_stack and heading_stack[-1][0] >= level:
                    heading_stack.pop()
                heading_stack.append((level, title))
                current_heading = " > ".join(t for _, t in heading_stack)
                current_lines.append((page.page_no, raw_line))
            else:
                current_lines.append((page.page_no, raw_line))
    _flush_section()

    res = ChunkingResult()
    for heading_path, p_start, p_end, lines in sections:
        full_text = "\n".join(line for _, line in lines).strip()
        if not full_text:
            continue

        parent_texts = recursive_split_text(
            full_text,
            chunk_size=parent_chunk_size,
            chunk_overlap=min(150, parent_chunk_size // 8),
        )
        for p_text in parent_texts:
            parent_idx = len(res.parents)
            res.parents.append(
                ParentChunkDraft(
                    heading_path=heading_path,
                    page_start=p_start,
                    page_end=p_end,
                    content=p_text,
                )
            )
            child_texts = split_markdown_aware(
                p_text,
                chunk_size=child_chunk_size,
                chunk_overlap=child_chunk_overlap,
            )
            for c_text in child_texts:
                # 尽量定位子块首句对应的真实页码
                matched_page = _infer_page_no(c_text, lines, default_page=p_start)
                res.children.append(
                    ChildChunkDraft(
                        parent_idx=parent_idx,
                        page_no=matched_page,
                        heading_path=heading_path,
                        content=c_text,
                    )
                )
    return res


def split_markdown_aware(
    text: str,
    chunk_size: int = 350,
    chunk_overlap: int = 60,
) -> list[str]:
    """Markdown 表格感知切分：长表格按完整行切分并为每个子块自动继承表头，普通文本走递归切分。"""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    lines = cleaned.splitlines()
    blocks: list[tuple[str, list[str]]] = []
    idx = 0
    text_buf: list[str] = []

    while idx < len(lines):
        cur = lines[idx].strip()
        nxt = lines[idx + 1].strip() if idx + 1 < len(lines) else ""
        if cur.startswith("|") and cur.endswith("|") and MD_TABLE_SEP_RE.match(nxt):
            if text_buf:
                blocks.append(("text", text_buf))
                text_buf = []
            tbl_lines = [lines[idx], lines[idx + 1]]
            idx += 2
            while idx < len(lines):
                row_s = lines[idx].strip()
                if row_s.startswith("|") and row_s.endswith("|"):
                    tbl_lines.append(lines[idx])
                    idx += 1
                else:
                    break
            blocks.append(("table", tbl_lines))
        else:
            text_buf.append(lines[idx])
            idx += 1
    if text_buf:
        blocks.append(("text", text_buf))

    if all(kind == "text" for kind, _ in blocks):
        return recursive_split_text(cleaned, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

    out: list[str] = []
    for kind, blk_lines in blocks:
        blk_text = "\n".join(blk_lines).strip()
        if not blk_text:
            continue
        if kind == "text":
            out.extend(recursive_split_text(blk_text, chunk_size=chunk_size, chunk_overlap=chunk_overlap))
            continue

        # 表格切分：短表格整体保留；长表格保留表头+分隔线，按完整数据行打包
        if len(blk_text) <= chunk_size or len(blk_lines) <= 3:
            out.append(blk_text)
            continue

        header_prefix = f"{blk_lines[0]}\n{blk_lines[1]}"
        row_buf: list[str] = []
        cur_len = len(header_prefix)
        for row_line in blk_lines[2:]:
            add_len = 1 + len(row_line)
            if row_buf and cur_len + add_len > chunk_size:
                out.append(header_prefix + "\n" + "\n".join(row_buf))
                row_buf = [row_line]
                cur_len = len(header_prefix) + add_len
            else:
                row_buf.append(row_line)
                cur_len += add_len
        if row_buf:
            out.append(header_prefix + "\n" + "\n".join(row_buf))

    return [c.strip() for c in out if c.strip()]


def _infer_page_no(
    child_text: str,
    lines: list[tuple[int, str]],
    default_page: int,
) -> int:
    probe = child_text.strip()[:24]
    if not probe:
        return default_page
    for page_no, line in lines:
        if probe[:12] in line:
            return page_no
    return default_page


def _enrich_contextual_prefixes(
    result: ChunkingResult,
    doc_title: str,
    llm_provider: LLMProvider,
    max_workers: int = 6,
) -> None:
    """E5 Contextual Retrieval：并发为每个子块生成上下文摘要前缀，消除切片孤立与代词指代不明。"""

    def _gen_one(child: ChildChunkDraft) -> str:
        parent = result.parents[child.parent_idx]
        prompt = (
            f"文档名称：{doc_title or '企业知识库文档'}\n"
            f"所属章节：{child.heading_path or '正文'}\n"
            f"所属父段落：\n{parent.content[:1200]}\n\n"
            f"待定位子片段：\n{child.content}\n\n"
            "请用 1 句简洁中文（不超过 60 字）概括该子片段在文档中的主体对象与上下文背景，用于提升检索准确率。"
            "仅输出这一句上下文摘要，不要加序号或解释。"
        )
        try:
            prefix = llm_provider.chat(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=160,
            )
            return prefix.strip()
        except Exception:
            # 单块生成失败不阻断整体入库
            return ""

    if max_workers <= 1 or len(result.children) <= 1:
        for child in result.children:
            child.contextual_prefix = _gen_one(child)
        return

    with ThreadPoolExecutor(max_workers=min(max_workers, len(result.children))) as pool:
        prefixes = list(pool.map(_gen_one, result.children))
    for child, prefix in zip(result.children, prefixes, strict=True):
        child.contextual_prefix = prefix
