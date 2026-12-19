"""LangGraph Agent 服务门面：托管 AsyncPostgresSaver、流式事件输出、多轮状态隔离与 HITL 恢复。"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import aclosing
from datetime import UTC, datetime
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from huida.agent.graph import build_agent_graph
from huida.agent.nodes import AgentDependencies
from huida.agent.state import AgentState
from huida.config import get_settings
from huida.observability.tracing import AuditTracer

logger = logging.getLogger(__name__)

AGENT_WALL_TIMEOUT_SEC = 90.0


def _extract_interrupt_payload(result_or_snapshot: Any) -> dict[str, Any] | None:
    """从 LangGraph ainvoke 返回值或 StateSnapshot 中提取挂起的 interrupt payload。"""
    if isinstance(result_or_snapshot, dict):
        interrupts = result_or_snapshot.get("__interrupt__")
        if interrupts:
            first = interrupts[0]
            val = getattr(first, "value", first)
            return dict(val) if isinstance(val, dict) else {"payload": val}
    tasks = getattr(result_or_snapshot, "tasks", None) or ()
    for task in tasks:
        for intr in getattr(task, "interrupts", None) or ():
            val = getattr(intr, "value", intr)
            return dict(val) if isinstance(val, dict) else {"payload": val}
    return None


class AgentService:
    """统一管理多智能体图生命周期、Checkpoint 持久化、SSE 事件流与人工审批恢复。"""

    def __init__(
        self,
        *,
        deps: AgentDependencies,
        database_url: str = "",
        checkpointer: Any | None = None,
        wall_timeout_sec: float = AGENT_WALL_TIMEOUT_SEC,
        tracer: AuditTracer | None = None,
    ) -> None:
        self.deps = deps
        self.database_url = database_url
        self.wall_timeout_sec = max(5.0, float(wall_timeout_sec))
        self.tracer = tracer or AuditTracer(get_settings())
        self._pool: AsyncConnectionPool | None = None
        self._checkpointer = checkpointer
        self.checkpointer_backend: str = "custom" if checkpointer is not None else "memory"
        self._graph = build_agent_graph(deps, checkpointer=checkpointer or MemorySaver())
        self._resume_locks: dict[str, asyncio.Lock] = {}

    def _lock_for_thread(self, thread_id: str) -> asyncio.Lock:
        if len(self._resume_locks) > 2048:
            # 清理当前空闲的锁防止无界增长
            idle_keys = [k for k, lk in self._resume_locks.items() if not lk.locked()]
            for k in idle_keys[:1024]:
                self._resume_locks.pop(k, None)
        return self._resume_locks.setdefault(thread_id, asyncio.Lock())

    async def open(self) -> None:
        """生产启动时初始化 AsyncPostgresSaver（数据库不可达时降级至 MemorySaver 并在 health 暴露）。"""
        if self._checkpointer is not None or not self.database_url:
            return
        try:
            self._pool = AsyncConnectionPool(
                conninfo=self.database_url,
                min_size=1,
                max_size=8,
                kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
                open=False,
            )
            await self._pool.open(wait=True)
            saver = AsyncPostgresSaver(self._pool)
            await saver.setup()
            self._checkpointer = saver
            self.checkpointer_backend = "postgres"
            self._graph = build_agent_graph(self.deps, checkpointer=saver)
            logger.info("AgentService initialized with AsyncPostgresSaver.")
        except Exception as exc:
            self.checkpointer_backend = "memory_degraded"
            logger.warning(
                "AsyncPostgresSaver unavailable (%s); falling back to MemorySaver.",
                exc.__class__.__name__,
            )
            if self._pool is not None:
                await self._pool.close()
                self._pool = None

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def stream_query(
        self,
        *,
        query: str,
        allowed_departments: Sequence[str],
        max_security_level: int = 1,
        kb_ids: list[int] | None = None,
        user_id: str = "anonymous",
        thread_id: str = "",
        request_id: str = "",
        is_disconnected: Callable[[], Awaitable[bool]] | None = None,
    ) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        """异步流式执行多智能体图：校验 thread 归属、重置每轮瞬态字段、支持超时预算与断连止损。"""
        tid = (thread_id or "").strip() or f"th-{uuid.uuid4().hex[:16]}"
        t_start = time.perf_counter()
        callbacks = self.tracer.langgraph_callbacks(
            trace_name="huida.agent.stream",
            user_id=user_id,
            session_id=tid,
            request_id=request_id,
            tags=["huida", "agent"],
        )
        config: dict[str, Any] = {"configurable": {"thread_id": tid}, "recursion_limit": 16}
        if callbacks:
            config["callbacks"] = callbacks

        # H2/H4: 线程级并发防重入保护 + 归属校验（防跨用户劫持与并发检查点交叉污染）
        thread_lock = self._lock_for_thread(tid)
        if thread_lock.locked():
            yield (
                "error",
                {
                    "code": "THREAD_BUSY",
                    "message": "当前会话正在处理中，请稍候再试",
                    "thread_id": tid,
                },
            )
            return

        async with thread_lock:
            existing_snapshot = await self._graph.aget_state(config)
            existing_values = getattr(existing_snapshot, "values", None) or {}
            owner_id = str(existing_values.get("user_id") or "").strip()
            if owner_id and owner_id != user_id:
                self.tracer.record_event(
                    "agent_thread_forbidden",
                    user_id=user_id,
                    thread_id=tid,
                    request_id=request_id,
                    metadata={"owner_id": owner_id},
                )
                yield (
                    "error",
                    {
                        "code": "THREAD_FORBIDDEN",
                        "message": "无权访问其他用户的会话线程",
                        "thread_id": tid,
                    },
                )
                return
            existing_pending = _extract_interrupt_payload(existing_snapshot)
            if existing_pending is not None:
                yield ("approval_required", {**existing_pending, "thread_id": tid})
                yield (
                    "done",
                    {
                        "thread_id": tid,
                        "awaiting_approval": True,
                        "approval_id": existing_pending.get("approval_id"),
                        "latency_ms": int((time.perf_counter() - t_start) * 1000),
                    },
                )
                return

            # 显式清空全部每轮瞬态字段，避免同 thread 多轮对话时上轮审批/检索/SQL 脏状态污染本轮
            initial_state: AgentState = {
                "thread_id": tid,
                "query": query,
                "allowed_departments": [str(d).strip() for d in allowed_departments if str(d).strip()] or ["public"],
                "max_security_level": max(1, min(3, int(max_security_level))),
                "kb_ids": kb_ids,
                "user_id": user_id,
                "request_id": request_id,
                "intent": "unknown",
                "resolved_query": "",
                "history_summary": str(existing_values.get("history_summary") or ""),
                "extracted_order_no": "",
                "extracted_keyword": "",
                "wants_refund": False,
                "refund_reason": "",
                "rag_citations": [],
                "rag_context": "",
                "policy_citation": "",
                "rag_refused": False,
                "generated_sql": "",
                "sql_error": "",
                "sql_retries": 0,
                "sql_blocked": False,
                "query_rows": [],
                "chart_spec": {},
                "tool_name": "",
                "tool_result": {},
                "pending_action": None,
                "approval_decision": None,
                "approval_reviewer": "",
                "approval_comment": "",
                "final_answer": "",
                "step_count": 0,
                "error": "",
            }

            async def _aborted() -> bool:
                return bool(is_disconnected is not None and await is_disconnected())

            yield ("step", {"node": "start", "status": "running", "label": "正在分析问题意图...", "thread_id": tid})

            if await _aborted():
                logger.info("Agent stream aborted before graph execution thread_id=%s", tid)
                return

            interrupt_payload: dict[str, Any] | None = None
            final_answer = ""
            pending_approval_in_flight = False
            emitted_token = False

            try:
                async with asyncio.timeout(self.wall_timeout_sec):
                    async with aclosing(
                        self._graph.astream(
                            initial_state,
                            config=config,
                            stream_mode=["updates", "custom"],
                        )
                    ) as stream:
                        async for chunk in stream:
                            if isinstance(chunk, tuple) and len(chunk) == 2:
                                mode, data = chunk
                            else:
                                mode, data = "updates", chunk

                            # synthesize_node 通过 get_stream_writer() 推送真实模型 Token
                            if mode == "custom":
                                if not isinstance(data, dict) or data.get("type") != "token":
                                    continue
                                content = str(data.get("content") or "")
                                if not content:
                                    continue
                                if await _aborted():
                                    logger.info("Agent stream client disconnected during token thread_id=%s", tid)
                                    return
                                emitted_token = True
                                yield ("delta", {"content": content})
                                continue

                            if not isinstance(data, dict):
                                continue
                            # 若 mcp_node 已落盘待审批单，必须允许 approval_node 完成 interrupt() 持久化，避免孤儿审批单
                            if not pending_approval_in_flight and await _aborted():
                                logger.info("Agent stream client disconnected mid-graph thread_id=%s", tid)
                                return

                            if "__interrupt__" in data:
                                interrupt_payload = _extract_interrupt_payload(data)
                                pending_approval_in_flight = False
                                if interrupt_payload and not await _aborted():
                                    yield ("approval_required", {**interrupt_payload, "thread_id": tid})
                                continue

                            for node_name, update in data.items():
                                if not isinstance(update, dict):
                                    continue
                                if node_name == "route":
                                    yield (
                                        "intent",
                                        {
                                            "intent": update.get("intent", "unknown"),
                                            "order_no": update.get("extracted_order_no", ""),
                                            "wants_refund": bool(update.get("wants_refund")),
                                        },
                                    )
                                elif node_name == "rag":
                                    yield (
                                        "citations",
                                        {
                                            "citations": update.get("rag_citations", []),
                                            "is_refused": bool(update.get("rag_refused")),
                                            "policy_citation": update.get("policy_citation", ""),
                                        },
                                    )
                                elif node_name == "sql":
                                    yield (
                                        "sql_result",
                                        {
                                            "sql": update.get("generated_sql", ""),
                                            "rows": update.get("query_rows", []),
                                            "chart_spec": update.get("chart_spec", {}),
                                            "error": update.get("sql_error", ""),
                                            "retries": int(update.get("sql_retries") or 0),
                                            "blocked": bool(update.get("sql_blocked")),
                                        },
                                    )
                                elif node_name == "mcp":
                                    if update.get("pending_action"):
                                        pending_approval_in_flight = True
                                    yield (
                                        "tool_result",
                                        {
                                            "tool_name": update.get("tool_name", ""),
                                            "result": update.get("tool_result", {}),
                                        },
                                    )
                                elif node_name == "synthesize":
                                    final_answer = str(update.get("final_answer") or "")
            except TimeoutError:
                logger.warning("Agent stream exceeded wall timeout (%ss) thread_id=%s", self.wall_timeout_sec, tid)
                self.tracer.record_event(
                    "agent_stream_timeout",
                    user_id=user_id,
                    thread_id=tid,
                    request_id=request_id,
                    metadata={"wall_timeout_sec": self.wall_timeout_sec},
                )
                yield (
                    "error",
                    {
                        "code": "AGENT_TIMEOUT",
                        "message": "智能副驾驶执行超时，请缩小问题范围后重试",
                        "thread_id": tid,
                    },
                )
                return

            if await _aborted():
                return

            # 离线模板/HITL 终态未经过真实 Token 流时，按行一次性补齐，禁止再按固定 48 字符伪流式切分
            if final_answer and not emitted_token:
                for line in final_answer.splitlines(keepends=True):
                    if await _aborted():
                        logger.info("Agent stream client disconnected during fallback delta thread_id=%s", tid)
                        return
                    yield ("delta", {"content": line})

            latency_ms = int((time.perf_counter() - t_start) * 1000)
            self.tracer.record_event(
                "agent_stream_completed",
                user_id=user_id,
                thread_id=tid,
                request_id=request_id,
                metadata={
                    "awaiting_approval": interrupt_payload is not None,
                    "approval_id": interrupt_payload.get("approval_id") if interrupt_payload else None,
                    "latency_ms": latency_ms,
                    "allowed_departments": list(initial_state["allowed_departments"]),
                    "max_security_level": initial_state["max_security_level"],
                },
            )
            yield (
                "done",
                {
                    "thread_id": tid,
                    "awaiting_approval": interrupt_payload is not None,
                    "approval_id": interrupt_payload.get("approval_id") if interrupt_payload else None,
                    "latency_ms": latency_ms,
                    "token_stream": emitted_token,
                },
            )

    async def get_thread_status(self, *, thread_id: str, user_id: str = "") -> dict[str, Any]:
        """查询会话线程状态：供发起人轮询审批终态与最终恢复答复，严格校验线程归属。"""
        tid = (thread_id or "").strip()
        if not tid:
            return {"ok": False, "status": "not_found", "thread_id": tid, "message": "thread_id 不能为空"}

        config: dict[str, Any] = {"configurable": {"thread_id": tid}, "recursion_limit": 16}
        snapshot = await self._graph.aget_state(config)
        values = getattr(snapshot, "values", None) or {}
        owner = str(values.get("user_id") or "").strip()
        if not owner or (user_id and owner != user_id):
            return {
                "ok": False,
                "status": "forbidden",
                "thread_id": tid,
                "user_id": owner,
                "message": "无权访问其他用户的会话线程",
            }
        if not values:
            return {"ok": False, "status": "not_found", "thread_id": tid, "message": "会话线程不存在"}

        pending = _extract_interrupt_payload(snapshot)
        final_answer = str(values.get("final_answer") or "")
        if pending is not None:
            status = "awaiting_approval"
        elif final_answer:
            status = "completed"
        else:
            status = "running"

        return {
            "ok": True,
            "thread_id": tid,
            "status": status,
            "user_id": owner,
            "intent": values.get("intent", ""),
            "approval_id": str(pending.get("approval_id")) if pending and pending.get("approval_id") else None,
            "pending_action": pending,
            "approval_decision": values.get("approval_decision"),
            "approval_reviewer": values.get("approval_reviewer", ""),
            "approval_comment": values.get("approval_comment", ""),
            "final_answer": final_answer,
            "updated_at": datetime.now(UTC).isoformat(),
        }

    async def resume_approval(
        self,
        *,
        thread_id: str,
        decision: str,
        reviewer: str,
        comment: str = "",
        approval_id: str | None = None,
    ) -> dict[str, Any]:
        """由 Java 业务核心在短事务提交后回调，带线程级并发锁与 approval_id 核验恢复 LangGraph 线程。"""
        tid = thread_id.strip()
        if not tid:
            return {"ok": False, "resumed": False, "message": "thread_id 不能为空"}

        async with self._lock_for_thread(tid):
            resume_cbs = self.tracer.langgraph_callbacks(
                trace_name="huida.agent.resume",
                user_id=reviewer,
                session_id=tid,
                tags=["huida", "agent", "hitl"],
            )
            config: dict[str, Any] = {"configurable": {"thread_id": tid}, "recursion_limit": 16}
            if resume_cbs:
                config["callbacks"] = resume_cbs
            snapshot = await self._graph.aget_state(config)
            pending = _extract_interrupt_payload(snapshot)
            if pending is None:
                values = getattr(snapshot, "values", None) or {}
                existing_answer = str(values.get("final_answer") or "")
                return {
                    "ok": True,
                    "resumed": False,
                    "idempotent": True,
                    "thread_id": tid,
                    "final_answer": existing_answer or "该会话无待恢复的人工审批挂起点",
                }

            if approval_id is not None and str(approval_id).strip():
                expected_id = str(pending.get("approval_id") or "").strip()
                if expected_id and expected_id != str(approval_id).strip():
                    return {
                        "ok": False,
                        "resumed": False,
                        "message": f"approval_id 不匹配（预期 {expected_id}）",
                    }

            try:
                async with asyncio.timeout(self.wall_timeout_sec):
                    resumed_state = await self._graph.ainvoke(
                        Command(
                            resume={
                                "decision": decision,
                                "reviewer": reviewer,
                                "comment": comment,
                            }
                        ),
                        config=config,
                    )
            except TimeoutError:
                self.tracer.record_event(
                    "agent_resume_timeout",
                    user_id=reviewer,
                    thread_id=tid,
                    metadata={"approval_id": approval_id or pending.get("approval_id")},
                )
                return {
                    "ok": False,
                    "resumed": False,
                    "message": "恢复会话超时，请稍后点击补偿重试",
                }
            self.tracer.record_event(
                "agent_approval_resumed",
                user_id=reviewer,
                thread_id=tid,
                metadata={
                    "approval_id": approval_id or pending.get("approval_id"),
                    "decision": resumed_state.get("approval_decision", decision),
                },
            )
            return {
                "ok": True,
                "resumed": True,
                "idempotent": False,
                "thread_id": tid,
                "decision": resumed_state.get("approval_decision", decision),
                "final_answer": str(resumed_state.get("final_answer") or ""),
            }
