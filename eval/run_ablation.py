"""论文第 5 章 E0–E5 自动化消融实验与异源 RAGAS 评测脚本。

示例用法：
  # 1. 小样本快速冒烟（每类题各抽 2 题共 8 题，验证全流程）
  uv run python eval/run_ablation.py --groups E0,E1,E3,E4 --limit 8

  # 2. 完整 40 题六组消融（论文第 5 章最终数据）
  uv run python eval/run_ablation.py --groups E0,E1,E2,E3,E4,E5
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# 允许直接通过 `uv run python eval/run_ablation.py` 运行并导入 eval.metrics
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from eval.metrics import (  # noqa: E402
    RagasJudge,
    compute_ir_metrics,
    compute_refusal_f1,
    has_inline_citation,
    is_answer_refusal,
)
from kb_qa.config import get_settings  # noqa: E402
from kb_qa.db.repository import DatabaseRepository  # noqa: E402
from kb_qa.generation.chat import ChatService  # noqa: E402
from kb_qa.ingestion.chunker import ChunkStrategy, chunk_pages  # noqa: E402
from kb_qa.ingestion.parser import ParsedPage, parse_document  # noqa: E402
from kb_qa.providers.embedding import EmbeddingProvider  # noqa: E402
from kb_qa.providers.llm import LLMProvider  # noqa: E402
from kb_qa.providers.ocr import OCRProvider  # noqa: E402
from kb_qa.providers.reranker import RerankProvider  # noqa: E402
from kb_qa.retrieval.engine import RetrievalEngine, RetrievalMode  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("eval.ablation")

CORPUS_DIR = ROOT_DIR / "data" / "raw"
CACHE_DIR = ROOT_DIR / "data" / "cache"
GOLDEN_PATH = ROOT_DIR / "eval" / "golden_set.jsonl"
RESULTS_DIR = ROOT_DIR / "eval" / "results"


@dataclass(frozen=True)
class ExperimentSpec:
    code: str
    label: str
    kb_name: str
    parse_mode: str  # 'pymupdf' | 'auto_ocr' | 'full_ocr'
    chunk_strategy: ChunkStrategy
    retrieval_mode: RetrievalMode
    use_rerank: bool
    use_parent_context: bool
    refusal_threshold: float | None


# E2/E3/E4 共享同一套已入库知识库（eval_kb_ocr_parent_child），避免重复 Embedding 计费
EXPERIMENT_SPECS: dict[str, ExperimentSpec] = {
    "E0": ExperimentSpec(
        code="E0",
        label="E0 (Baseline: PyMuPDF + 递归 + 纯向量)",
        kb_name="eval_kb_e0_pymupdf_recursive",
        parse_mode="pymupdf",
        chunk_strategy="recursive",
        retrieval_mode="dense",
        use_rerank=False,
        use_parent_context=False,
        refusal_threshold=None,
    ),
    "E1": ExperimentSpec(
        code="E1",
        label="E1 (+Vision OCR 视觉解析)",
        kb_name="eval_kb_e1_ocr_recursive",
        parse_mode="auto_ocr",
        chunk_strategy="recursive",
        retrieval_mode="dense",
        use_rerank=False,
        use_parent_context=False,
        refusal_threshold=None,
    ),
    "E2": ExperimentSpec(
        code="E2",
        label="E2 (+Markdown 结构化父子块)",
        kb_name="eval_kb_e2_ocr_parent_child",
        parse_mode="auto_ocr",
        chunk_strategy="parent_child",
        retrieval_mode="dense",
        use_rerank=False,
        use_parent_context=True,
        refusal_threshold=None,
    ),
    "E3": ExperimentSpec(
        code="E3",
        label="E3 (+ParadeDB 混合检索 RRF)",
        kb_name="eval_kb_e2_ocr_parent_child",
        parse_mode="auto_ocr",
        chunk_strategy="parent_child",
        retrieval_mode="hybrid",
        use_rerank=False,
        use_parent_context=True,
        refusal_threshold=None,
    ),
    "E4": ExperimentSpec(
        code="E4",
        label="E4 (+Rerank 精排与阈值拒答 · 推荐版)",
        kb_name="eval_kb_e2_ocr_parent_child",
        parse_mode="auto_ocr",
        chunk_strategy="parent_child",
        retrieval_mode="hybrid",
        use_rerank=True,
        use_parent_context=True,
        refusal_threshold=0.58,
    ),
    "E5": ExperimentSpec(
        code="E5",
        label="E5 (+Contextual Retrieval 上下文增强)",
        kb_name="eval_kb_e5_ocr_contextual",
        parse_mode="auto_ocr",
        chunk_strategy="contextual",
        retrieval_mode="hybrid",
        use_rerank=True,
        use_parent_context=True,
        refusal_threshold=0.58,
    ),
}


def load_golden_set(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    items = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if limit is None or limit >= len(items):
        return items

    # 抽样时按四类题型均衡抽取，确保小样本也覆盖全部评测维度
    buckets: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        buckets.setdefault(item["category"], []).append(item)

    selected: list[dict[str, Any]] = []
    idx = 0
    while len(selected) < limit:
        added = False
        for cat in ("fact", "scanned_table", "cross_section", "unanswerable"):
            arr = buckets.get(cat, [])
            if idx < len(arr) and len(selected) < limit:
                selected.append(arr[idx])
                added = True
        if not added:
            break
        idx += 1
    return selected


def get_or_parse_pages(
    pdf_path: Path,
    parse_mode: str,
    ocr_provider: OCRProvider | None,
) -> list[ParsedPage]:
    """带磁盘缓存的解析函数：避免重复调用云端 OCR API。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"{pdf_path.stem}.{parse_mode}.json"
    if cache_file.exists():
        raw = json.loads(cache_file.read_text(encoding="utf-8"))
        return [ParsedPage(page_no=p["page_no"], markdown=p["markdown"]) for p in raw]

    # 先用 PyMuPDF 读取文本层，判断是否为扫描件
    pymupdf_pages = parse_document(pdf_path, parse_engine="pymupdf")
    if parse_mode == "pymupdf":
        pages = pymupdf_pages
    elif parse_mode == "full_ocr":
        pages = parse_document(pdf_path, parse_engine="vision_ocr", ocr_provider=ocr_provider)
    else:
        # auto_ocr：若文档为扫描件（平均每页不足 30 字符），调用视觉 OCR 并支持复用已缓存的 .vision_ocr.md
        avg_chars = sum(len(p.markdown) for p in pymupdf_pages) / max(1, len(pymupdf_pages))
        if avg_chars < 30:
            md_cache = CACHE_DIR / f"{pdf_path.stem}.vision_ocr.md"
            if md_cache.exists():
                pages = _parse_cached_markdown_pages(md_cache.read_text(encoding="utf-8"))
            else:
                pages = parse_document(pdf_path, parse_engine="vision_ocr", ocr_provider=ocr_provider)
        else:
            pages = pymupdf_pages

    cache_file.write_text(
        json.dumps([{"page_no": p.page_no, "markdown": p.markdown} for p in pages], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return pages


def _parse_cached_markdown_pages(md_text: str) -> list[ParsedPage]:
    pages: list[ParsedPage] = []
    parts = md_text.split("<!-- Page ")
    for part in parts:
        part = part.strip()
        if not part:
            continue
        first_end = part.find("-->")
        if first_end == -1:
            continue
        pno = int(part[:first_end].strip())
        body = part[first_end + 3 :].strip()
        pages.append(ParsedPage(page_no=pno, markdown=body))
    return pages


def ensure_experiment_kb(
    *,
    spec: ExperimentSpec,
    repo: DatabaseRepository,
    embedding_provider: EmbeddingProvider,
    ocr_provider: OCRProvider,
    llm_provider: LLMProvider,
    rebuild: bool = False,
) -> int:
    """确保实验知识库已完成 3 份语料入库，已存在且非 rebuild 时直接复用索引。"""
    kbs = repo.list_knowledge_bases()
    existing = next((k for k in kbs if k["name"] == spec.kb_name), None)
    if existing is None:
        created = repo.create_knowledge_base(
            name=spec.kb_name,
            description=f"消融实验专用库：{spec.label}",
            department_code="eval",
        )
        kb_id = int(created["id"])
    else:
        kb_id = int(existing["id"])
        existing_docs = repo.list_documents(kb_id=kb_id)
        if existing_docs and not rebuild:
            logger.info("Reusing indexed KB '%s' (id=%d, docs=%d).", spec.kb_name, kb_id, len(existing_docs))
            return kb_id
        for d in existing_docs:
            repo.delete_document(int(d["id"]))

    pdfs = sorted(CORPUS_DIR.glob("*.pdf"))
    if not pdfs:
        raise FileNotFoundError(f"No PDF files found in {CORPUS_DIR}")

    settings = get_settings()
    for pdf in pdfs:
        logger.info("[%s] Indexing %s (parse=%s, chunk=%s)...", spec.code, pdf.name, spec.parse_mode, spec.chunk_strategy)
        pages = get_or_parse_pages(pdf, spec.parse_mode, ocr_provider)
        file_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()
        doc_rec = repo.create_document(
            kb_id=kb_id,
            filename=pdf.name,
            file_hash=file_hash,
            parse_engine="vision_ocr" if spec.parse_mode != "pymupdf" else "pymupdf",
            chunk_strategy=spec.chunk_strategy,
        )
        doc_id = int(doc_rec["id"])

        chunk_result = chunk_pages(
            pages=pages,
            strategy=spec.chunk_strategy,
            recursive_chunk_size=settings.recursive_chunk_size,
            recursive_chunk_overlap=settings.recursive_chunk_overlap,
            parent_chunk_size=settings.parent_chunk_size,
            child_chunk_size=settings.child_chunk_size,
            child_chunk_overlap=settings.child_chunk_overlap,
            doc_title=pdf.name,
            llm_provider=llm_provider if spec.chunk_strategy == "contextual" else None,
        )

        if not chunk_result.children:
            repo.update_document_status(doc_id=doc_id, status="completed", page_count=len(pages))
            logger.info("[%s] %s produced 0 text chunks (expected for PyMuPDF on scanned PDF).", spec.code, pdf.name)
            continue

        embeddings = embedding_provider.embed_texts([c.search_text for c in chunk_result.children])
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
        p_cnt, c_cnt = repo.insert_chunks_batch(doc_id=doc_id, kb_id=kb_id, parents=parent_rows, children=child_rows)
        repo.update_document_status(doc_id=doc_id, status="completed", page_count=len(pages))
        logger.info("[%s] Indexed %s -> %d parents, %d children.", spec.code, pdf.name, p_cnt, c_cnt)

    return kb_id


def run_single_group(
    *,
    spec: ExperimentSpec,
    kb_id: int,
    questions: list[dict[str, Any]],
    chat_service: ChatService,
    judge: RagasJudge | None,
    workers: int = 4,
) -> dict[str, Any]:
    def _eval_one(item: tuple[int, dict[str, Any]]) -> dict[str, Any]:
        idx, q = item
        logger.info("[%s] (%d/%d) %s [%s]", spec.code, idx, len(questions), q["id"], q["category"])
        res = chat_service.answer(
            question=q["question"],
            kb_ids=[kb_id],
            retrieval_mode=spec.retrieval_mode,
            use_rerank=spec.use_rerank,
            use_parent_context=spec.use_parent_context,
            refusal_threshold=spec.refusal_threshold,
            user_id=f"eval_{spec.code}",
        )

        citations = res["citations"]
        answer_text = res["answer"]
        timings = res["timings_ms"]
        total_ms = int(timings.get("total_ms", 0))
        ret_ms = (
            int(timings.get("embedding_ms", 0))
            + int(timings.get("dense_ms", 0))
            + int(timings.get("bm25_ms", 0))
            + int(timings.get("rerank_ms", 0))
        )

        predicted_refused = is_answer_refusal(answer_text, bool(res["is_refused"]))

        ir_dict: dict[str, float] | None = None
        citation_flag: float | None = None
        if not q["is_unanswerable"]:
            ir = compute_ir_metrics(
                citations,
                expected_doc=q.get("expected_doc"),
                expected_pages=q.get("expected_pages", []),
                expected_keywords=q.get("expected_keywords", []),
                k=5,
            )
            ir_dict = asdict(ir)
            citation_flag = 1.0 if has_inline_citation(answer_text) else 0.0

        ragas_dict: dict[str, Any] | None = None
        if judge is not None:
            try:
                scores = judge.score(
                    question=q["question"],
                    ground_truth=q["ground_truth"],
                    answer=answer_text,
                    contexts=[c.get("parent_content") or c.get("snippet", "") for c in citations],
                    is_unanswerable=bool(q["is_unanswerable"]),
                )
                ragas_dict = asdict(scores)
            except Exception as exc:
                logger.warning("[%s] Judge failed on %s: %s", spec.code, q["id"], exc)

        return {
            "detail": {
                "id": q["id"],
                "category": q["category"],
                "question": q["question"],
                "ground_truth": q["ground_truth"],
                "is_unanswerable": q["is_unanswerable"],
                "answer": answer_text,
                "predicted_refused": predicted_refused,
                "threshold_refused": res["is_refused"],
                "top_score": res["top_score"],
                "timings_ms": timings,
                "ir_metrics": ir_dict,
                "ragas": ragas_dict,
                "cited_sources": [f"{c['filename']}#P{c['page_no']}" for c in citations],
            },
            "total_ms": total_ms,
            "ret_ms": ret_ms,
            "refusal_pair": (bool(q["is_unanswerable"]), predicted_refused),
            "ir_dict": ir_dict,
            "citation_flag": citation_flag,
            "ragas_dict": ragas_dict,
            "category": q["category"],
        }

    indexed_questions = list(enumerate(questions, start=1))
    if workers <= 1 or len(indexed_questions) <= 1:
        outcomes = [_eval_one(item) for item in indexed_questions]
    else:
        with ThreadPoolExecutor(max_workers=min(workers, len(indexed_questions))) as pool:
            outcomes = list(pool.map(_eval_one, indexed_questions))

    details = [o["detail"] for o in outcomes]
    latencies = [o["total_ms"] for o in outcomes]
    retrieval_latencies = [o["ret_ms"] for o in outcomes]
    refusal_pairs = [o["refusal_pair"] for o in outcomes]
    answerable_ir = [o["ir_dict"] for o in outcomes if o["ir_dict"] is not None]
    scanned_hits = [
        o["ir_dict"]["hit_at_k"]
        for o in outcomes
        if o["ir_dict"] is not None and o["category"] == "scanned_table"
    ]
    citation_flags = [o["citation_flag"] for o in outcomes if o["citation_flag"] is not None]
    ragas_list = [o["ragas_dict"] for o in outcomes if o["ragas_dict"] is not None]

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    detail_path = RESULTS_DIR / f"details_{spec.code}.jsonl"
    detail_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in details) + "\n",
        encoding="utf-8",
    )

    def _mean(vals: list[float]) -> float:
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    lat_sorted = sorted(latencies)
    p50 = lat_sorted[len(lat_sorted) // 2] if lat_sorted else 0
    p95_idx = min(len(lat_sorted) - 1, int(len(lat_sorted) * 0.95)) if lat_sorted else 0
    p95 = lat_sorted[p95_idx] if lat_sorted else 0
    refusal_stats = compute_refusal_f1(refusal_pairs)

    return {
        "group": spec.code,
        "label": spec.label,
        "parse_mode": spec.parse_mode,
        "chunk_strategy": spec.chunk_strategy,
        "retrieval_mode": spec.retrieval_mode,
        "use_rerank": spec.use_rerank,
        "sample_size": len(questions),
        "recall_at_5": _mean([m["hit_at_k"] for m in answerable_ir]),
        "scanned_recall_at_5": _mean(scanned_hits),
        "mrr_at_5": _mean([m["mrr_at_k"] for m in answerable_ir]),
        "ndcg_at_5": _mean([m["ndcg_at_k"] for m in answerable_ir]),
        "context_precision": _mean([r["context_precision"] for r in ragas_list]) if ragas_list else None,
        "context_recall": _mean([r["context_recall"] for r in ragas_list]) if ragas_list else None,
        "faithfulness": _mean([r["faithfulness"] for r in ragas_list]) if ragas_list else None,
        "response_relevancy": _mean([r["response_relevancy"] for r in ragas_list]) if ragas_list else None,
        "citation_rate": _mean(citation_flags),
        **refusal_stats,
        "avg_retrieval_ms": round(statistics.mean(retrieval_latencies)) if retrieval_latencies else 0,
        "p50_latency_ms": p50,
        "p95_latency_ms": p95,
    }


def write_markdown_report(summary: dict[str, Any], out_path: Path) -> None:
    lines = [
        "# 论文第 5 章 · E0–E5 消融实验实测汇总报告",
        "",
        f"- 生成时间：{summary['generated_at']}",
        f"- 评测集规模：{summary['sample_size']} 题（来源：`eval/golden_set.jsonl`）",
        f"- 生成模型：`{summary['llm_model']}` ｜ 向量模型：`{summary['embedding_model']}` ｜ 重排模型：`{summary['rerank_model']}`",
        f"- 异源裁判模型：`{summary['judge_model'] or '未启用（--skip-judge）'}` ｜ BM25 引擎：`{summary['bm25_backend']}`",
        "",
        "| 实验组 | Recall@5 | 扫描件 Recall@5 | MRR@5 | Context Precision | Context Recall | Faithfulness | Response Relevancy | 拒答 F1 | 引用率 | 平均检索(ms) | P50 延迟(ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    def _fmt(v: float | None) -> str:
        return "-" if v is None else f"{v * 100:.1f}%"

    for r in summary["results"]:
        lines.append(
            f"| {r['group']} | {_fmt(r['recall_at_5'])} | {_fmt(r['scanned_recall_at_5'])} | "
            f"{r['mrr_at_5']:.3f} | {_fmt(r['context_precision'])} | {_fmt(r['context_recall'])} | "
            f"{_fmt(r['faithfulness'])} | {_fmt(r['response_relevancy'])} | {_fmt(r['refusal_f1'])} | "
            f"{_fmt(r['citation_rate'])} | {r['avg_retrieval_ms']} | {r['p50_latency_ms']} |"
        )

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="运行 kb-qa-rag E0–E5 消融实验并输出 RAGAS 评测报告")
    parser.add_argument("--groups", default="E0,E1,E2,E3,E4", help="逗号分隔的实验组，如 E0,E1,E2,E3,E4,E5")
    parser.add_argument("--limit", type=int, default=None, help="抽样评测题数（按四类题型均衡抽取；不填跑全量 40 题）")
    parser.add_argument("--skip-judge", action="store_true", help="跳过 RAGAS 裁判打分（仅测 IR 指标与延迟）")
    parser.add_argument("--rebuild", action="store_true", help="强制清空并重建实验知识库索引")
    parser.add_argument("--workers", type=int, default=4, help="并发评测线程数（默认 4）")
    args = parser.parse_args()

    group_codes = [g.strip().upper() for g in args.groups.split(",") if g.strip()]
    for code in group_codes:
        if code not in EXPERIMENT_SPECS:
            raise ValueError(f"Unknown group '{code}'. Valid options: {list(EXPERIMENT_SPECS.keys())}")

    settings = get_settings()
    repo = DatabaseRepository(settings.database_url)
    repo.open()
    repo.init_schema()

    try:
        emb = EmbeddingProvider(settings)
        ocr = OCRProvider(settings)
        llm = LLMProvider(settings)
        rerank = RerankProvider(settings)
        retrieval = RetrievalEngine(settings=settings, repo=repo, embedding_provider=emb, rerank_provider=rerank)
        chat = ChatService(settings=settings, repo=repo, retrieval_engine=retrieval, llm_provider=llm)
        judge = None if args.skip_judge else RagasJudge(settings)

        questions = load_golden_set(GOLDEN_PATH, limit=args.limit)
        logger.info("Loaded %d questions from %s", len(questions), GOLDEN_PATH)

        kb_cache: dict[str, int] = {}
        results: list[dict[str, Any]] = []
        for code in group_codes:
            spec = EXPERIMENT_SPECS[code]
            if spec.kb_name not in kb_cache:
                kb_cache[spec.kb_name] = ensure_experiment_kb(
                    spec=spec,
                    repo=repo,
                    embedding_provider=emb,
                    ocr_provider=ocr,
                    llm_provider=llm,
                    rebuild=args.rebuild,
                )
            row = run_single_group(
                spec=spec,
                kb_id=kb_cache[spec.kb_name],
                questions=questions,
                chat_service=chat,
                judge=judge,
                workers=args.workers,
            )
            results.append(row)

        summary = {
            "generated_at": datetime.now(UTC).isoformat(),
            "sample_size": len(questions),
            "bm25_backend": repo.bm25_backend,
            "llm_model": llm.model,
            "embedding_model": emb.model,
            "rerank_model": rerank.model,
            "judge_model": judge.model_name if judge else None,
            "results": results,
        }
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        summary_path = RESULTS_DIR / "ablation_summary.json"
        report_path = RESULTS_DIR / "ablation_report.md"
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        write_markdown_report(summary, report_path)
        logger.info("Saved ablation results to %s and %s", summary_path, report_path)
        print("\n" + report_path.read_text(encoding="utf-8"))
    finally:
        repo.close()


if __name__ == "__main__":
    main()
