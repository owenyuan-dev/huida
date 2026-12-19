"""基于检索上下文的忠实问答生成、角标引用溯源与 SSE 流式推送服务。"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterator
from typing import Any

from huida.config import Settings
from huida.db.repository import CandidateChunk, DatabaseRepository
from huida.observability.tracing import AuditTracer
from huida.providers.llm import LLMProvider
from huida.retrieval.engine import RetrievalDebugTrace, RetrievalEngine, RetrievalMode
from huida.retrieval.query_rewriter import CONTEXT_PREFIX_RE

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是一个严谨的企业知识库问答助手。请严格遵守以下规则：
1. 只能依据下方【参考资料】中的真实内容回答问题，严禁编造或引入资料外的事实。
2. 回答中的每一个关键结论或数据，都必须在句末使用对应的角标（如 [1]、[2]）标注出处。
3. 若【参考资料】不足以回答用户问题，必须明确回答：“根据当前知识库检索到的资料，暂无法确认该问题的答案。”，不得猜测。
4. 语言简洁、结构清晰，必要时使用条理化的 Markdown 列表或表格呈现。"""

REFUSAL_TEMPLATE = (
    "根据当前知识库检索到的资料，暂无法确认该问题的准确答案。"
    "（触发原因：{reason}）"
)


def build_citation_context(
    candidates: list[CandidateChunk],
    *,
    use_parent_context: bool = True,
    max_context_chars: int = 12000,
) -> tuple[str, list[dict[str, Any]]]:
    """回溯父块并按 parent_id 去重，构造编号 [1..N] 的参考资料文本与溯源元数据（带总字数护栏）。"""
    citations: list[dict[str, Any]] = []
    context_blocks: list[str] = []
    seen_parents: set[int] = set()
    total_chars = 0

    for cand in candidates:
        if use_parent_context and cand.parent_id in seen_parents:
            continue
        seen_parents.add(cand.parent_id)

        raw_text = cand.parent_content if use_parent_context else cand.content
        remaining = max_context_chars - total_chars
        if remaining <= 120 and citations:
            break
        text_for_llm = raw_text[:remaining] if len(raw_text) > remaining else raw_text
        total_chars += len(text_for_llm)

        ref_index = len(citations) + 1
        citations.append(
            {
                "ref_index": ref_index,
                "chunk_id": cand.chunk_id,
                "parent_id": cand.parent_id,
                "doc_id": cand.doc_id,
                "kb_id": cand.kb_id,
                "filename": cand.filename,
                "source_url": cand.source_url,
                "page_no": cand.page_no,
                "heading_path": cand.heading_path,
                "snippet": cand.content,
                "parent_content": cand.parent_content,
                "dense_rank": cand.dense_rank,
                "dense_score": cand.dense_score,
                "bm25_rank": cand.bm25_rank,
                "bm25_score": cand.bm25_score,
                "rrf_score": cand.rrf_score,
                "rerank_score": cand.rerank_score,
            }
        )
        header = f"[{ref_index}] 来源：{cand.filename}（第 {cand.page_no} 页"
        if cand.heading_path:
            header += f"｜{cand.heading_path}"
        header += "）"
        context_blocks.append(f"{header}\n{text_for_llm}")

    return "\n\n---\n\n".join(context_blocks), citations


def build_qa_messages(question: str, context_text: str) -> list[dict[str, str]]:
    user_prompt = (
        f"【参考资料】\n{context_text}\n\n"
        f"【用户问题】\n{question}\n\n"
        "请严格依据【参考资料】作答，并附带 [1][2] 形式的来源角标："
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def _sse_event(event: str, payload: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


class ChatService:
    """编排完整在线问答链路：检索 → 重排/拒答 → 父块回溯 → 流式生成 → 审计入库。"""

    def __init__(
        self,
        settings: Settings,
        repo: DatabaseRepository,
        retrieval_engine: RetrievalEngine,
        llm_provider: LLMProvider | None = None,
        tracer: AuditTracer | None = None,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.retrieval_engine = retrieval_engine
        self.llm_provider = llm_provider or LLMProvider(settings)
        self.tracer = tracer or AuditTracer(settings)
        if self.retrieval_engine.llm_provider is None:
            self.retrieval_engine.llm_provider = self.llm_provider

    def _can_use_semantic_cache(
        self,
        *,
        question: str,
        use_semantic_cache: bool,
        retrieval_mode: RetrievalMode,
    ) -> bool:
        if not use_semantic_cache or retrieval_mode == "bm25":
            return False
        # 带多轮对话或业务订单上下文前缀的问题不做跨会话语义缓存命中/写入
        return not bool(CONTEXT_PREFIX_RE.match((question or "").strip()))

    def _try_semantic_cache(
        self,
        *,
        question: str,
        kb_ids: list[int] | None,
        use_semantic_cache: bool,
        retrieval_mode: RetrievalMode = "hybrid",
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> tuple[list[float] | None, dict[str, Any] | None, int]:
        if not self._can_use_semantic_cache(
            question=question,
            use_semantic_cache=use_semantic_cache,
            retrieval_mode=retrieval_mode,
        ):
            return None, None, 0
        t0 = time.perf_counter()
        try:
            has_entries_fn = getattr(self.repo, "has_semantic_cache_entries", None)
            if callable(has_entries_fn):
                has_entries = (
                    has_entries_fn(
                        kb_ids,
                        max_security_level=max_security_level,
                        allowed_departments=allowed_departments,
                    )
                    if max_security_level is not None or allowed_departments is not None
                    else has_entries_fn(kb_ids)
                )
                if not has_entries:
                    return None, None, 0
            q_vec = self.retrieval_engine.embedding_provider.embed_query(question)
            if max_security_level is not None:
                hit = self.repo.lookup_semantic_cache(
                    kb_ids=kb_ids,
                    query_vec=q_vec,
                    min_similarity=0.96,
                    max_security_level=max_security_level,
                    allowed_departments=allowed_departments,
                )
            else:
                lookup_kwargs: dict[str, Any] = {
                    "kb_ids": kb_ids,
                    "query_vec": q_vec,
                    "min_similarity": 0.96,
                }
                if max_security_level is not None:
                    lookup_kwargs["max_security_level"] = max_security_level
                if allowed_departments is not None:
                    lookup_kwargs["allowed_departments"] = allowed_departments
                hit = self.repo.lookup_semantic_cache(**lookup_kwargs)
            return q_vec, hit, int((time.perf_counter() - t0) * 1000)
        except Exception:
            return None, None, 0

    def _maybe_store_semantic_cache(
        self,
        *,
        use_semantic_cache: bool,
        use_rerank: bool,
        retrieval_mode: RetrievalMode,
        kb_ids: list[int] | None,
        question: str,
        q_vec: list[float] | None,
        answer: str,
        citations: list[dict[str, Any]],
        is_refused: bool,
        top_score: float | None,
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> None:
        if not self._can_use_semantic_cache(
            question=question,
            use_semantic_cache=use_semantic_cache,
            retrieval_mode=retrieval_mode,
        ):
            return
        if not use_rerank or is_refused or not citations:
            return
        if top_score is not None and top_score < 0.72:
            return
        vec: list[float] | None = None
        try:
            vec = q_vec or self.retrieval_engine.embedding_provider.embed_query(question)
            kwargs: dict[str, Any] = {
                "kb_ids": kb_ids,
                "question": question,
                "query_vec": vec,
                "answer": answer,
                "citations": citations,
                "top_score": top_score,
                "model": self.llm_provider.model,
                "max_entries": self.settings.semantic_cache_max_entries,
                "ttl_days": self.settings.semantic_cache_ttl_days,
            }
            if max_security_level is not None:
                kwargs["max_security_level"] = max_security_level
            if allowed_departments is not None:
                kwargs["allowed_departments"] = allowed_departments
            self.repo.save_semantic_cache(**kwargs)
        except TypeError:
            # 兼容旧仓储时宁可不写缓存，也不能落一条缺少密级/部门作用域的缓存
            return
        except Exception:
            pass

    def answer(
        self,
        *,
        question: str,
        kb_ids: list[int] | None = None,
        retrieval_mode: RetrievalMode = "hybrid",
        use_rerank: bool = True,
        use_parent_context: bool = True,
        top_k: int | None = None,
        top_n: int | None = None,
        refusal_threshold: float | None = None,
        max_per_doc: int | None = None,
        use_query_rewrite: bool = False,
        use_semantic_cache: bool = False,
        user_id: str = "anonymous",
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> dict[str, Any]:
        """同步问答接口（供批量消融实验、小程序非流式降级、全渠道客服与语义缓存加速调用）。"""
        t_start = time.perf_counter()
        q_vec, cache_hit, cache_ms = self._try_semantic_cache(
            question=question,
            kb_ids=kb_ids,
            use_semantic_cache=use_semantic_cache,
            retrieval_mode=retrieval_mode,
            max_security_level=max_security_level,
            allowed_departments=allowed_departments,
        )
        if cache_hit is not None:
            total_ms = int((time.perf_counter() - t_start) * 1000)
            timings = {"cache_ms": cache_ms, "total_ms": total_ms}
            log_id = self.repo.save_qa_log(
                user_id=user_id,
                kb_ids=kb_ids or [],
                question=question,
                answer=cache_hit["answer"],
                retrieval_mode=f"{retrieval_mode}+cache",
                use_rerank=use_rerank,
                is_refused=False,
                top_score=cache_hit["top_score"],
                citations=cache_hit["citations"],
                metrics=timings,
                latency_ms=total_ms,
            )
            self.tracer.record_event(
                "rag_chat_completed",
                user_id=user_id,
                metadata={
                    "log_id": log_id,
                    "retrieval_mode": f"{retrieval_mode}+cache",
                    "cache_hit": True,
                    "is_refused": False,
                    "citations_count": len(cache_hit["citations"]),
                    "latency_ms": total_ms,
                    "max_security_level": max_security_level,
                },
            )
            return {
                "log_id": log_id,
                "question": question,
                "answer": cache_hit["answer"],
                "is_refused": False,
                "refusal_reason": "",
                "top_score": cache_hit["top_score"],
                "citations": cache_hit["citations"],
                "timings_ms": timings,
                "model": cache_hit["model"] or self.llm_provider.model,
                "cache_hit": True,
                "cache_similarity": cache_hit["similarity"],
                "rewritten_queries": [],
            }

        retrieve_kwargs: dict[str, Any] = {
            "query": question,
            "kb_ids": kb_ids,
            "retrieval_mode": retrieval_mode,
            "use_rerank": use_rerank,
            "top_k": top_k,
            "top_n": top_n,
            "refusal_threshold": refusal_threshold,
            "max_per_doc": max_per_doc if max_per_doc is not None else self.settings.max_chunks_per_doc,
            "deduplicate_parents": use_parent_context,
            "enable_query_rewrite": use_query_rewrite,
            "precomputed_query_vec": q_vec,
        }
        if max_security_level is not None:
            retrieve_kwargs["max_security_level"] = max_security_level
        if allowed_departments is not None:
            retrieve_kwargs["allowed_departments"] = allowed_departments
        trace = self.retrieval_engine.retrieve(**retrieve_kwargs)

        context_text, citations = build_citation_context(
            trace.final_candidates,
            use_parent_context=use_parent_context,
            max_context_chars=self.settings.max_context_chars,
        )

        if trace.is_refused:
            answer_text = REFUSAL_TEMPLATE.format(reason=trace.refusal_reason)
        else:
            t_gen = time.perf_counter()
            messages = build_qa_messages(question=question, context_text=context_text)
            answer_text = self.llm_provider.chat(messages=messages)
            trace.timings_ms["generation_ms"] = int((time.perf_counter() - t_gen) * 1000)

        total_ms = int((time.perf_counter() - t_start) * 1000)
        trace.timings_ms["total_ms"] = total_ms

        self._maybe_store_semantic_cache(
            use_semantic_cache=use_semantic_cache,
            use_rerank=use_rerank,
            retrieval_mode=retrieval_mode,
            kb_ids=kb_ids,
            question=question,
            q_vec=q_vec or getattr(trace, "query_vec", None),
            answer=answer_text,
            citations=citations,
            is_refused=trace.is_refused,
            top_score=trace.top_score,
            max_security_level=max_security_level,
            allowed_departments=allowed_departments,
        )

        log_id = self.repo.save_qa_log(
            user_id=user_id,
            kb_ids=kb_ids or [],
            question=question,
            answer=answer_text,
            retrieval_mode=retrieval_mode,
            use_rerank=use_rerank,
            is_refused=trace.is_refused,
            top_score=trace.top_score,
            citations=citations,
            metrics=trace.timings_ms,
            latency_ms=total_ms,
        )
        self.tracer.record_event(
            "rag_chat_completed",
            user_id=user_id,
            metadata={
                "log_id": log_id,
                "retrieval_mode": retrieval_mode,
                "is_refused": trace.is_refused,
                "citations_count": len(citations),
                "latency_ms": total_ms,
                "max_security_level": max_security_level,
            },
        )
        return {
            "log_id": log_id,
            "question": question,
            "answer": answer_text,
            "is_refused": trace.is_refused,
            "refusal_reason": trace.refusal_reason,
            "top_score": trace.top_score,
            "citations": citations,
            "timings_ms": trace.timings_ms,
            "model": self.llm_provider.model,
            "cache_hit": False,
            "rewritten_queries": trace.rewritten_queries,
        }

    def stream_answer(
        self,
        *,
        question: str,
        kb_ids: list[int] | None = None,
        retrieval_mode: RetrievalMode = "hybrid",
        use_rerank: bool = True,
        use_parent_context: bool = True,
        top_k: int | None = None,
        top_n: int | None = None,
        refusal_threshold: float | None = None,
        max_per_doc: int | None = None,
        use_query_rewrite: bool = False,
        use_semantic_cache: bool = False,
        user_id: str = "anonymous",
        max_security_level: int | None = None,
        allowed_departments: list[str] | None = None,
    ) -> Iterator[str]:
        """SSE 流式问答：按 status → citations → delta → done 协议推送（支持语义缓存极速命中与异常 error 事件兜底）。"""
        t_start = time.perf_counter()
        try:
            yield _sse_event("status", {"stage": "retrieving", "message": "正在执行语义缓存与知识库检索..."})

            q_vec, cache_hit, cache_ms = self._try_semantic_cache(
                question=question,
                kb_ids=kb_ids,
                use_semantic_cache=use_semantic_cache,
                retrieval_mode=retrieval_mode,
                max_security_level=max_security_level,
                allowed_departments=allowed_departments,
            )
            if cache_hit is not None:
                timings = {"cache_ms": cache_ms, "ttft_ms": cache_ms}
                yield _sse_event(
                    "citations",
                    {
                        "citations": cache_hit["citations"],
                        "is_refused": False,
                        "top_score": cache_hit["top_score"],
                        "bm25_backend": self.repo.bm25_backend,
                        "timings_ms": timings,
                        "cache_hit": True,
                        "cache_similarity": cache_hit["similarity"],
                        "rewritten_queries": [],
                    },
                )
                yield _sse_event("delta", {"content": cache_hit["answer"]})
                total_ms = int((time.perf_counter() - t_start) * 1000)
                timings["total_ms"] = total_ms
                log_id = self.repo.save_qa_log(
                    user_id=user_id,
                    kb_ids=kb_ids or [],
                    question=question,
                    answer=cache_hit["answer"],
                    retrieval_mode=f"{retrieval_mode}+cache",
                    use_rerank=use_rerank,
                    is_refused=False,
                    top_score=cache_hit["top_score"],
                    citations=cache_hit["citations"],
                    metrics=timings,
                    latency_ms=total_ms,
                )
                self.tracer.record_event(
                    "rag_stream_completed",
                    user_id=user_id,
                    metadata={
                        "log_id": log_id,
                        "retrieval_mode": f"{retrieval_mode}+cache",
                        "cache_hit": True,
                        "is_refused": False,
                        "citations_count": len(cache_hit["citations"]),
                        "latency_ms": total_ms,
                        "max_security_level": max_security_level,
                    },
                )
                yield _sse_event(
                    "done",
                    {
                        "log_id": log_id,
                        "is_refused": False,
                        "timings_ms": timings,
                        "model": cache_hit["model"] or self.llm_provider.model,
                        "cache_hit": True,
                        "cache_similarity": cache_hit["similarity"],
                    },
                )
                return

            stream_retrieve_kwargs: dict[str, Any] = {
                "query": question,
                "kb_ids": kb_ids,
                "retrieval_mode": retrieval_mode,
                "use_rerank": use_rerank,
                "top_k": top_k,
                "top_n": top_n,
                "refusal_threshold": refusal_threshold,
                "max_per_doc": max_per_doc if max_per_doc is not None else self.settings.max_chunks_per_doc,
                "deduplicate_parents": use_parent_context,
                "enable_query_rewrite": use_query_rewrite,
                "precomputed_query_vec": q_vec,
            }
            if max_security_level is not None:
                stream_retrieve_kwargs["max_security_level"] = max_security_level
            if allowed_departments is not None:
                stream_retrieve_kwargs["allowed_departments"] = allowed_departments
            trace: RetrievalDebugTrace = self.retrieval_engine.retrieve(**stream_retrieve_kwargs)

            context_text, citations = build_citation_context(
                trace.final_candidates,
                use_parent_context=use_parent_context,
                max_context_chars=self.settings.max_context_chars,
            )
            yield _sse_event(
                "citations",
                {
                    "citations": citations,
                    "is_refused": trace.is_refused,
                    "top_score": trace.top_score,
                    "bm25_backend": trace.bm25_backend,
                    "timings_ms": trace.timings_ms,
                    "cache_hit": False,
                    "rewritten_queries": trace.rewritten_queries,
                },
            )

            chunks_out: list[str] = []
            if trace.is_refused:
                refusal_text = REFUSAL_TEMPLATE.format(reason=trace.refusal_reason)
                chunks_out.append(refusal_text)
                yield _sse_event("delta", {"content": refusal_text})
            else:
                yield _sse_event(
                    "status",
                    {"stage": "generating", "message": f"正在调用 {self.llm_provider.model} 生成溯源回答..."},
                )
                messages = build_qa_messages(question=question, context_text=context_text)
                t_gen = time.perf_counter()
                ttft_recorded = False
                for token in self.llm_provider.stream_chat(messages=messages):
                    if not ttft_recorded:
                        trace.timings_ms["ttft_ms"] = int((time.perf_counter() - t_start) * 1000)
                        ttft_recorded = True
                    chunks_out.append(token)
                    yield _sse_event("delta", {"content": token})
                trace.timings_ms["generation_ms"] = int((time.perf_counter() - t_gen) * 1000)

            full_answer = "".join(chunks_out)
            total_ms = int((time.perf_counter() - t_start) * 1000)
            trace.timings_ms["total_ms"] = total_ms

            self._maybe_store_semantic_cache(
                use_semantic_cache=use_semantic_cache,
                use_rerank=use_rerank,
                retrieval_mode=retrieval_mode,
                kb_ids=kb_ids,
                question=question,
                q_vec=q_vec or getattr(trace, "query_vec", None),
                answer=full_answer,
                citations=citations,
                is_refused=trace.is_refused,
                top_score=trace.top_score,
                max_security_level=max_security_level,
                allowed_departments=allowed_departments,
            )

            log_id = self.repo.save_qa_log(
                user_id=user_id,
                kb_ids=kb_ids or [],
                question=question,
                answer=full_answer,
                retrieval_mode=retrieval_mode,
                use_rerank=use_rerank,
                is_refused=trace.is_refused,
                top_score=trace.top_score,
                citations=citations,
                metrics=trace.timings_ms,
                latency_ms=total_ms,
            )
            self.tracer.record_event(
                "rag_stream_completed",
                user_id=user_id,
                metadata={
                    "log_id": log_id,
                    "retrieval_mode": retrieval_mode,
                    "cache_hit": False,
                    "is_refused": trace.is_refused,
                    "citations_count": len(citations),
                    "latency_ms": total_ms,
                    "max_security_level": max_security_level,
                },
            )
            yield _sse_event(
                "done",
                {
                    "log_id": log_id,
                    "is_refused": trace.is_refused,
                    "timings_ms": trace.timings_ms,
                    "model": self.llm_provider.model,
                    "cache_hit": False,
                },
            )
        except Exception as exc:
            logger.exception("SSE stream_answer failed (%s)", exc.__class__.__name__)
            self.tracer.record_event(
                "rag_stream_failed",
                user_id=user_id,
                metadata={"error_type": exc.__class__.__name__},
            )
            yield _sse_event("error", {"code": "CHAT_STREAM_ERROR", "message": "问答生成异常，请稍后重试"})
