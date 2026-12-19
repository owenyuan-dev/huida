"""T2.3 单测：LangGraph HITL 闭环（小额直退、大额 >=200 interrupt() 挂起、批准/驳回 Command(resume) 与幂等保护）。"""

from __future__ import annotations

from typing import Any

import pytest

from huida.agent.nodes import AgentDependencies
from huida.agent.service import AgentService
from huida.db.repository import CandidateChunk
from huida.retrieval.engine import RetrievalDebugTrace


class _FakeBizClient:
    def __init__(self, *, requires_approval: bool, amount: float) -> None:
        self.requires_approval = requires_approval
        self.amount = amount
        self.calls: list[dict[str, Any]] = []

    async def create_refund_draft(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(kwargs)
        if self.requires_approval:
            return {
                "ok": True,
                "orderNo": kwargs["order_no"],
                "departmentCode": "ops_dept",
                "amount": self.amount,
                "threshold": 200.0,
                "orderStatus": "refund_pending",
                "requiresHumanApproval": True,
                "approvalId": "88",
                "message": "金额达到人工审批阈值，已生成待审批任务",
            }
        return {
            "ok": True,
            "orderNo": kwargs["order_no"],
            "departmentCode": "ops_dept",
            "amount": self.amount,
            "threshold": 200.0,
            "orderStatus": "refunded",
            "requiresHumanApproval": False,
            "approvalId": None,
            "message": "小额订单退款已直接完成",
        }


class _FakeRetrieval:
    def retrieve(self, query: str, **_kwargs: Any) -> RetrievalDebugTrace:
        return RetrievalDebugTrace(
            query=query,
            retrieval_mode="hybrid",
            use_rerank=True,
            bm25_backend="python_jieba",
            final_candidates=[
                CandidateChunk(
                    chunk_id=10,
                    parent_id=10,
                    doc_id=2,
                    kb_id=1,
                    filename="售后退款制度.pdf",
                    page_no=2,
                    heading_path="大额审批",
                    content="满200元退款需运营主管或管理员人工审批。",
                    contextual_prefix="",
                    parent_content="满200元退款需运营主管或管理员人工审批。",
                    rerank_score=0.93,
                )
            ],
            top_score=0.93,
            is_refused=False,
        )


@pytest.mark.asyncio
async def test_small_refund_executes_without_hitl_interrupt() -> None:
    biz = _FakeBizClient(requires_approval=False, amount=168.0)
    svc = AgentService(deps=AgentDependencies(biz_client=biz))  # type: ignore[arg-type]

    events = [
        ev
        async for ev in svc.stream_query(
            query="帮我把订单 ORD-20261203-002 发起退款（包装轻微破损）",
            allowed_departments=["ops_dept"],
            max_security_level=2,
            user_id="ops_user",
            thread_id="th-small-1",
        )
    ]
    event_names = [name for name, _ in events]
    assert "approval_required" not in event_names
    done_payload = dict(events)["done"]
    assert done_payload["awaiting_approval"] is False
    assert "168.0" in "".join(p["content"] for n, p in events if n == "delta")


@pytest.mark.asyncio
async def test_large_refund_interrupts_and_resumes_on_approve_and_idempotent_replay() -> None:
    biz = _FakeBizClient(requires_approval=True, amount=389.0)
    svc = AgentService(
        deps=AgentDependencies(
            retrieval_engine=_FakeRetrieval(),  # type: ignore[arg-type]
            biz_client=biz,  # type: ignore[arg-type]
        )
    )

    events = [
        ev
        async for ev in svc.stream_query(
            query="查一下订单 ORD-20261205-003，对照售后退款制度判断是否可退，符合就发起退款（客户买错了）",
            allowed_departments=["ops_dept"],
            max_security_level=2,
            user_id="ops_user",
            thread_id="th-large-approve",
        )
    ]
    event_map = {name: payload for name, payload in events}
    assert "citations" in event_map
    assert "approval_required" in event_map
    assert event_map["approval_required"]["approval_id"] == "88"
    assert event_map["done"]["awaiting_approval"] is True
    # 确认 RAG 制度引用已随草稿传给 Java
    assert "售后退款制度.pdf" in biz.calls[0]["policy_citation"]

    # HU-32：发起人可轮询到等待审批状态；跨用户轮询被拒绝
    pending_status = await svc.get_thread_status(thread_id="th-large-approve", user_id="ops_user")
    assert pending_status["status"] == "awaiting_approval"
    assert pending_status["approval_id"] == "88"
    forbidden_status = await svc.get_thread_status(thread_id="th-large-approve", user_id="rd_user")
    assert forbidden_status["status"] == "forbidden"

    # Java 审批通过后回调恢复
    resumed = await svc.resume_approval(
        thread_id="th-large-approve",
        decision="approved",
        reviewer="ops_manager",
        comment="符合退货条件",
    )
    assert resumed["ok"] is True
    assert resumed["resumed"] is True
    assert resumed["decision"] == "approved"
    assert "审批已通过" in resumed["final_answer"]
    assert "ORD-20261205-003" in resumed["final_answer"]

    completed_status = await svc.get_thread_status(thread_id="th-large-approve", user_id="ops_user")
    assert completed_status["status"] == "completed"
    assert completed_status["approval_decision"] == "approved"
    assert "审批已通过" in completed_status["final_answer"]

    # 幂等重放恢复：不再报错，返回幂等结果
    replay = await svc.resume_approval(
        thread_id="th-large-approve",
        decision="approved",
        reviewer="ops_manager",
    )
    assert replay["ok"] is True
    assert replay["resumed"] is False
    assert replay["idempotent"] is True


@pytest.mark.asyncio
async def test_large_refund_resume_rejected_produces_rejection_message() -> None:
    biz = _FakeBizClient(requires_approval=True, amount=389.0)
    svc = AgentService(deps=AgentDependencies(biz_client=biz))  # type: ignore[arg-type]

    _ = [
        ev
        async for ev in svc.stream_query(
            query="给订单 ORD-20261205-003 发起退款（超过退货期）",
            allowed_departments=["ops_dept"],
            max_security_level=2,
            user_id="ops_user",
            thread_id="th-large-reject",
        )
    ]

    resumed = await svc.resume_approval(
        thread_id="th-large-reject",
        decision="rejected",
        reviewer="ops_manager",
        comment="已超过7天退货期限",
    )
    assert resumed["ok"] is True
    assert resumed["resumed"] is True
    assert resumed["decision"] == "rejected"
    assert "审批已驳回" in resumed["final_answer"]
    assert "7天" in resumed["final_answer"]


@pytest.mark.asyncio
async def test_multiturn_same_thread_resets_transient_state_and_blocks_cross_user() -> None:
    """H2 回归：同 thread 审批后第二轮对话重置瞬态字段（不复读上轮审批结果），且跨用户 thread_id 被拒绝。"""

    class _BizWithInventory(_FakeBizClient):
        async def check_inventory(self, **_kwargs: Any) -> dict[str, Any]:
            return {
                "items": [{"skuCode": "HD-OPS-003", "name": "加密安全芯片", "stock": 42, "price": 199.0}],
                "count": 1,
            }

    biz = _BizWithInventory(requires_approval=True, amount=389.0)
    svc = AgentService(deps=AgentDependencies(biz_client=biz))  # type: ignore[arg-type]

    # Turn 1: 触发大额退款并完成审批
    _ = [
        ev
        async for ev in svc.stream_query(
            query="给订单 ORD-20261205-003 发起退款（客户买错了）",
            allowed_departments=["ops_dept"],
            max_security_level=2,
            user_id="ops_user",
            thread_id="th-multi-1",
        )
    ]
    res = await svc.resume_approval(thread_id="th-multi-1", decision="approved", reviewer="ops_manager", approval_id="88")
    assert res["ok"] is True

    # 跨用户访问同一个 thread_id 必须拒绝
    cross_events = [
        ev
        async for ev in svc.stream_query(
            query="查询加密安全芯片库存",
            allowed_departments=["ops_dept"],
            max_security_level=2,
            user_id="other_user",
            thread_id="th-multi-1",
        )
    ]
    assert cross_events[0][0] == "error"
    assert cross_events[0][1]["code"] == "THREAD_FORBIDDEN"

    # Turn 2: 同用户在同一 thread 继续查询库存，绝不能复读 Turn 1 的“审批已通过”
    turn2_events = [
        ev
        async for ev in svc.stream_query(
            query="帮我查一下加密安全芯片库存",
            allowed_departments=["ops_dept"],
            max_security_level=2,
            user_id="ops_user",
            thread_id="th-multi-1",
        )
    ]
    turn2_text = "".join(p["content"] for n, p in turn2_events if n == "delta")
    assert "审批已通过" not in turn2_text
    assert "加密安全芯片" in turn2_text
    assert "42" in turn2_text


@pytest.mark.asyncio
async def test_idempotent_refund_hit_does_not_create_zombie_interrupt() -> None:
    """H5 回归：Java 返回 idempotentHit=True 时不再挂起新的僵尸 interrupt()。"""

    class _IdempotentBiz:
        async def create_refund_draft(self, **kwargs: Any) -> dict[str, Any]:
            return {
                "ok": True,
                "orderNo": kwargs["order_no"],
                "departmentCode": "ops_dept",
                "amount": 389.0,
                "threshold": 200.0,
                "orderStatus": "refund_pending",
                "requiresHumanApproval": True,
                "idempotentHit": True,
                "approvalId": "88",
                "message": "该订单已存在待审批单，请勿重复提交",
            }

    svc = AgentService(deps=AgentDependencies(biz_client=_IdempotentBiz()))  # type: ignore[arg-type]
    events = [
        ev
        async for ev in svc.stream_query(
            query="帮我把订单 ORD-20261205-003 发起退款（重复提交）",
            allowed_departments=["ops_dept"],
            max_security_level=2,
            user_id="ops_user",
            thread_id="th-idem-hit",
        )
    ]
    event_map = dict(events)
    assert "approval_required" not in event_map
    assert event_map["done"]["awaiting_approval"] is False
    text = "".join(p["content"] for n, p in events if n == "delta")
    assert "待审批单" in text
