"""统一检索引擎：稠密向量 + 中文 BM25 + RRF 融合 + Cross-Encoder 重排 + 拒答判定。"""

from __future__ import annotations

import time
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Literal

from huida.config import Settings
from huida.db.repository import CandidateChunk, DatabaseRepository
from huida.providers.embedding import EmbeddingProvider
from huida.providers.llm import LLMProvider
from huida.providers.reranker import RerankProvider
from huida.retrieval.query_rewriter import rewrite_and_decompose_query

RetrievalMode = Literal["dense", "bm25", "hybrid"]

# 进程级有界召回线程池：按配置复用，避免每个请求创建/销毁线程池
@lru_cache(maxsize=4)
def _get_recall_executor(workers: int) -> ThreadPoolExecutor:
    return ThreadPoolExecutor(max_workers=max(1, int(workers)), thread_name_prefix="huida-recall")


@contextmanager
def _recall_pool(workers: int = 32):
    yield _get_recall_executor(workers)


@dataclass
class RetrievalDebugTrace:
    """保留全阶段中间结果与耗时，用于前端“检索调试对比台”与论文第 5 章延迟拆解。"""

    query: str
    retrieval_mode: RetrievalMode
    use_rerank: bool
    bm25_backend: str
    dense_candidates: list[CandidateChunk] = field(default_factory=list)
    bm25_candidates: list[CandidateChunk] = field(default_factory=list)
    fused_candidates: list[CandidateChunk] = field(default_factory=list)
    final_candidates: list[CandidateChunk] = field(default_factory=list)
    top_score: float | None = None
    is_refused: bool = False
    refusal_reason: str = ""
    rewritten_queries: list[str] = field(default_factory=list)
    timings_ms: dict[str, int] = field(default_factory=dict)
    query_vec: list[float] | None = field(default=None, repr=False)


def rrf_fuse_lists(
    ranked_lists: list[tuple[str, list[CandidateChunk]]],
    *,
    rrf_k: int = 60,
    top_k: int = 20,
) -> list[CandidateChunk]:
    """通用多路倒数排名融合算法（支持双路及多子查询并行召回融合）。"""
    merged: dict[int, CandidateChunk] = {}

    for channel, items in ranked_lists:
        for rank, item in enumerate(items, start=1):
            rrf_contrib = 1.0 / (rrf_k + rank)
            existing = merged.get(item.chunk_id)
            if existing is not None:
                existing.rrf_score = (existing.rrf_score or 0.0) + rrf_contrib
                if channel == "dense" and (existing.dense_rank is None or rank < existing.dense_rank):
                    existing.dense_rank = rank
                    existing.dense_score = item.dense_score
                elif channel == "bm25" and (existing.bm25_rank is None or rank < existing.bm25_rank):
                    existing.bm25_rank = rank
                    existing.bm25_score = item.bm25_score
            else:
                merged[item.chunk_id] = CandidateChunk(
                    chunk_id=item.chunk_id,
                    parent_id=item.parent_id,
                    doc_id=item.doc_id,
                    kb_id=item.kb_id,
                    filename=item.filename,
                    page_no=item.page_no,
                    heading_path=item.heading_path,
                    content=item.content,
                    contextual_prefix=item.contextual_prefix,
                    parent_content=item.parent_content,
                    source_url=item.source_url,
                    dense_rank=rank if channel == "dense" else None,
                    dense_score=item.dense_score if channel == "dense" else None,
                    bm25_rank=rank if channel == "bm25" else None,
                    bm25_score=item.bm25_score if channel == "bm25" else None,
                    rrf_score=rrf_contrib,
                )

    fused = sorted(merged.values(), key=lambda c: c.rrf_score or 0.0, reverse=True)
    return fused[:top_k]


def rrf_fuse(
    dense_list: list[CandidateChunk],
    bm25_list: list[CandidateChunk],
    *,
    rrf_k: int = 60,
    top_k: int = 20,
) -> list[CandidateChunk]:
    """倒数排名融合算法（Reciprocal Rank Fusion）：RRF(d) = Σ 1 / (k + r_m(d))。"""
    return rrf_fuse_lists([("dense", dense_list), ("bm25", bm25_list)], rrf_k=rrf_k, top_k=top_k)


def diversify_by_document(
    candidates: list[CandidateChunk],
    *,
    top_n: int,
    max_per_doc: int | None = None,
    deduplicate_parents: bool = False,
) -> list[CandidateChunk]:
    """跨文档多样性重排约束：支持父块去重后限制单一文档占满 Top-N，提升跨文档/跨章节对比召回。"""
    if not candidates:
        return []

    filtered_candidates = candidates
    if deduplicate_parents:
        seen_parents: set[int] = set()
        filtered_candidates = []
        for cand in candidates:
            if cand.parent_id not in seen_parents:
                seen_parents.add(cand.parent_id)
                filtered_candidates.append(cand)

    if max_per_doc is None or max_per_doc <= 0:
        return filtered_candidates[:top_n]

    unique_docs = {c.doc_id for c in filtered_candidates}
    if len(unique_docs) <= 1:
        return filtered_candidates[:top_n]

    selected: list[CandidateChunk] = []
    overflow: list[CandidateChunk] = []
    doc_counts: dict[int, int] = {}

    for cand in filtered_candidates:
        cnt = doc_counts.get(cand.doc_id, 0)
        if cnt < max_per_doc:
            selected.append(cand)
            doc_counts[cand.doc_id] = cnt + 1
            if len(selected) >= top_n:
                return selected
        else:
            overflow.append(cand)

    # 若受限后不足 top_n，再按原得分补齐
    for cand in overflow:
        if len(selected) >= top_n:
            break
        selected.append(cand)
    return selected


class RetrievalEngine:
    """支持纯向量 / 纯 BM25 / 混合 RRF / +Rerank 全模式切换，适配消融实验 E0–E5。"""

    def __init__(
        self,
        settings: Settings,
        repo: DatabaseRepository,
        embedding_provider: EmbeddingProvider | None = None,
        rerank_provider: RerankProvider | None = None,
        llm_provider: LLMProvider | None = None,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.embedding_provider = embedding_provider or EmbeddingProvider(settings)
        self.rerank_provider = rerank_provider or RerankProvider(settings)
        self.llm_provider = llm_provider
        self.recall_workers = max(1, int(settings.retrieval_recall_workers))

    def retrieve(
        self,
        query: str,
        *,
        kb_ids: list[int] | None = None,
        retrieval_mode: RetrievalMode = "hybrid",
        use_rerank: bool = True,
        top_k: int | None = None,
        top_n: int | None = None,
        refusal_threshold: float | None = None,
        max_per_doc: int | None = None,
        deduplicate_parents: bool = False,
        enable_query_rewrite: bool = False,
        precomputed_query_vec: list[float] | None = None,
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> RetrievalDebugTrace:
        k = top_k or self.settings.retrieval_top_k
        n = top_n or self.settings.rerank_top_n
        threshold = (
            self.settings.refusal_threshold
            if refusal_threshold is None
            else refusal_threshold
        )

        trace = RetrievalDebugTrace(
            query=query,
            retrieval_mode=retrieval_mode,
            use_rerank=use_rerank,
            bm25_backend=self.repo.bm25_backend,
        )

        # 0. 可选查询改写与子问题拆解（简单单跳问句 0ms 自动跳过）
        sub_queries = [query]
        rank_query = query
        if enable_query_rewrite and self.llm_provider is not None:
            trw = time.perf_counter()
            rw = rewrite_and_decompose_query(query, self.llm_provider)
            sub_queries = rw.sub_queries
            rank_query = rw.standalone_query
            if rw.rewritten:
                trace.timings_ms["query_rewrite_ms"] = int((time.perf_counter() - trw) * 1000)
                trace.rewritten_queries = list(sub_queries)

        ranked_lists: list[tuple[str, list[CandidateChunk]]] = []
        dense_all: list[CandidateChunk] = []
        bm25_all: list[CandidateChunk] = []

        # 1. Embedding（支持单查询复用预计算向量）
        q_vecs: list[list[float]] = []
        if retrieval_mode in {"dense", "hybrid"}:
            t0 = time.perf_counter()
            if len(sub_queries) == 1 and sub_queries[0] == query and precomputed_query_vec is not None:
                q_vecs = [precomputed_query_vec]
            else:
                q_vecs = self.embedding_provider.embed_texts(sub_queries)
                if len(sub_queries) == 1 and sub_queries[0] == query and q_vecs:
                    trace.query_vec = q_vecs[0]
            trace.timings_ms["embedding_ms"] = int((time.perf_counter() - t0) * 1000)

        # 2. Dense 与 BM25 并发召回（减少 hybrid / 多子查询串行等待）
        need_dense = retrieval_mode in {"dense", "hybrid"} and bool(q_vecs)
        need_bm25 = retrieval_mode in {"bm25", "hybrid"} and bool(sub_queries)

        def _run_dense(qv: list[float]) -> tuple[int, list[CandidateChunk]]:
            t_d = time.perf_counter()
            kwargs: dict[str, object] = {"kb_ids": kb_ids, "top_k": k}
            if max_security_level is not None:
                kwargs["max_security_level"] = max_security_level
            if allowed_departments is not None:
                kwargs["allowed_departments"] = allowed_departments
            res_d = self.repo.search_dense(qv, **kwargs)  # type: ignore[arg-type]
            return int((time.perf_counter() - t_d) * 1000), res_d

        def _run_bm25(sq: str) -> tuple[int, list[CandidateChunk]]:
            t_b = time.perf_counter()
            kwargs: dict[str, object] = {"kb_ids": kb_ids, "top_k": k}
            if max_security_level is not None:
                kwargs["max_security_level"] = max_security_level
            if allowed_departments is not None:
                kwargs["allowed_departments"] = allowed_departments
            res_b = self.repo.search_bm25(sq, **kwargs)  # type: ignore[arg-type]
            return int((time.perf_counter() - t_b) * 1000), res_b

        total_tasks = (len(q_vecs) if need_dense else 0) + (len(sub_queries) if need_bm25 else 0)
        if total_tasks > 1:
            t_par = time.perf_counter()
            with _recall_pool(self.recall_workers) as pool:
                dense_futs: list[Future[tuple[int, list[CandidateChunk]]]] = (
                    [pool.submit(_run_dense, qv) for qv in q_vecs] if need_dense else []
                )
                bm25_futs: list[Future[tuple[int, list[CandidateChunk]]]] = (
                    [pool.submit(_run_bm25, sq) for sq in sub_queries] if need_bm25 else []
                )
                if dense_futs:
                    dense_elapsed = 0
                    for fut in dense_futs:
                        ms, res_d = fut.result()
                        dense_elapsed = max(dense_elapsed, ms)
                        ranked_lists.append(("dense", res_d))
                        if not dense_all:
                            dense_all = res_d
                    trace.timings_ms["dense_ms"] = dense_elapsed
                    trace.dense_candidates = dense_all
                if bm25_futs:
                    bm25_elapsed = 0
                    for fut in bm25_futs:
                        ms, res_b = fut.result()
                        bm25_elapsed = max(bm25_elapsed, ms)
                        ranked_lists.append(("bm25", res_b))
                        if not bm25_all:
                            bm25_all = res_b
                    trace.timings_ms["bm25_ms"] = bm25_elapsed
                    trace.bm25_candidates = bm25_all
            trace.timings_ms["recall_wall_ms"] = int((time.perf_counter() - t_par) * 1000)
        else:
            if need_dense:
                ms, res_d = _run_dense(q_vecs[0])
                ranked_lists.append(("dense", res_d))
                trace.dense_candidates = res_d
                trace.timings_ms["dense_ms"] = ms
            if need_bm25:
                ms, res_b = _run_bm25(sub_queries[0])
                ranked_lists.append(("bm25", res_b))
                trace.bm25_candidates = res_b
                trace.timings_ms["bm25_ms"] = ms

        # 3. 候选合并（hybrid 或多子查询走 RRF；多子查询适当放宽融合池上限以保留单子问高命中片段）
        if retrieval_mode == "hybrid" or len(sub_queries) > 1:
            fused_top_k = min(35, k + 15) if len(sub_queries) > 1 else k
            trace.fused_candidates = rrf_fuse_lists(
                ranked_lists,
                rrf_k=self.settings.rrf_k,
                top_k=fused_top_k,
            )
        elif retrieval_mode == "dense":
            trace.fused_candidates = list(trace.dense_candidates[:k])
        else:
            trace.fused_candidates = list(trace.bm25_candidates[:k])

        if not trace.fused_candidates:
            trace.is_refused = True
            trace.refusal_reason = "知识库中未检索到与当前问题相关的文档片段。"
            return trace

        # 4. 交叉编码器精排（Cross-Encoder Rerank）
        if use_rerank:
            t3 = time.perf_counter()
            doc_texts = [
                (f"{c.contextual_prefix}\n{c.content}".strip() if c.contextual_prefix else c.content)
                for c in trace.fused_candidates
            ]
            # Cross-Encoder 单次请求已对全部候选打分，尽量返回更多重排分供多样性筛选与长尾子问保留
            rerank_fetch = len(trace.fused_candidates) if max_per_doc else n
            reranked = self.rerank_provider.rerank(query=rank_query, documents=doc_texts, top_n=rerank_fetch)
            trace.timings_ms["rerank_ms"] = int((time.perf_counter() - t3) * 1000)

            scored_list: list[CandidateChunk] = []
            for item in reranked:
                if 0 <= item.index < len(trace.fused_candidates):
                    cand = trace.fused_candidates[item.index]
                    cand.rerank_score = item.relevance_score
                    scored_list.append(cand)

            final_list = diversify_by_document(
                scored_list,
                top_n=n,
                max_per_doc=max_per_doc,
                deduplicate_parents=deduplicate_parents,
            )
            trace.final_candidates = final_list
            trace.top_score = final_list[0].rerank_score if final_list else 0.0

            if trace.top_score is not None and trace.top_score < threshold:
                trace.is_refused = True
                trace.refusal_reason = (
                    f"最高重排相关性分值（{trace.top_score:.3f}）低于置信度拒答阈值（{threshold:.2f}），"
                    "为避免模型幻觉已触发安全拒答。"
                )
        else:
            trace.final_candidates = diversify_by_document(
                trace.fused_candidates,
                top_n=n,
                max_per_doc=max_per_doc,
                deduplicate_parents=deduplicate_parents,
            )
            first = trace.final_candidates[0]
            trace.top_score = first.rrf_score or first.dense_score or first.bm25_score

        return trace
