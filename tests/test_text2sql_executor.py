"""T1.8 Safe Text2SQL 只读执行器与错误自愈重试单测。"""

from __future__ import annotations

from typing import Any

import pytest

from huida.config import Settings
from huida.text2sql.executor import Text2SQLExecutor, sanitize_db_error


class _SequenceGenerator:
    def __init__(self, outputs: list[str]) -> None:
        self._outputs = list(outputs)
        self.calls: list[list[dict[str, str]]] = []

    async def generate_sql(self, messages: list[dict[str, str]]) -> str:
        self.calls.append(messages)
        return self._outputs.pop(0)


class _FakeRunner:
    def __init__(self, outcomes: list[list[dict[str, Any]] | Exception]) -> None:
        self._outcomes = list(outcomes)
        self.executed_sqls: list[str] = []

    async def execute_readonly(self, sql: str, *, timeout_ms: int) -> list[dict[str, Any]]:
        self.executed_sqls.append(sql)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.mark.asyncio
async def test_executor_succeeds_first_attempt_with_dept_injection() -> None:
    gen = _SequenceGenerator(["```sql\nSELECT channel, SUM(total_amount) AS gmv FROM orders GROUP BY channel\n```"])
    runner = _FakeRunner([[{"channel": "wecom", "gmv": 897.0}]])
    executor = Text2SQLExecutor(settings=Settings(), generator=gen, runner=runner)

    res = await executor.run("统计各渠道销售额", allowed_departments=["ops_dept"])
    assert res.ok is True
    assert res.retries == 0
    assert res.rows == [{"channel": "wecom", "gmv": 897.0}]
    assert "orders.department_code IN ('ops_dept')" in runner.executed_sqls[0]


@pytest.mark.asyncio
async def test_executor_self_heals_after_sql_execution_error() -> None:
    gen = _SequenceGenerator(
        [
            "SELECT bad_col FROM orders",
            "SELECT order_no, total_amount FROM orders",
        ]
    )
    runner = _FakeRunner(
        [
            RuntimeError('column "bad_col" does not exist'),
            [{"order_no": "ORD-20261201-001", "total_amount": 598.0}],
        ]
    )
    executor = Text2SQLExecutor(settings=Settings(), generator=gen, runner=runner, max_retries=2)

    res = await executor.run("查订单金额", allowed_departments=["ops_dept"])
    assert res.ok is True
    assert res.retries == 1
    assert len(gen.calls) == 2
    assert "bad_col" in gen.calls[1][1]["content"]


@pytest.mark.asyncio
async def test_executor_self_heals_after_guard_block() -> None:
    gen = _SequenceGenerator(
        [
            "SELECT * FROM approval_tasks",
            "SELECT order_no, status FROM orders WHERE status = 'refund_pending'",
        ]
    )
    runner = _FakeRunner([[{"order_no": "ORD-20261205-003", "status": "refund_pending"}]])
    executor = Text2SQLExecutor(settings=Settings(), generator=gen, runner=runner, max_retries=2)

    res = await executor.run("查退款中的订单", allowed_departments=["ops_dept"])
    assert res.ok is True
    assert res.retries == 1
    assert len(runner.executed_sqls) == 1


@pytest.mark.asyncio
async def test_executor_returns_blocked_when_all_attempts_violate_guard() -> None:
    gen = _SequenceGenerator(["DROP TABLE orders", "DELETE FROM orders", "SELECT * FROM qa_logs"])
    runner = _FakeRunner([])
    executor = Text2SQLExecutor(settings=Settings(), generator=gen, runner=runner, max_retries=2)

    res = await executor.run("清理测试数据", allowed_departments=["ops_dept"])
    assert res.ok is False
    assert res.blocked_by_guard is True
    assert res.retries == 2
    assert len(runner.executed_sqls) == 0


def test_sanitize_db_error_masks_connection_string_and_timeout() -> None:
    e1 = RuntimeError("connection failed to postgresql://huida:secret@127.0.0.1:5433/huida\nstack")
    masked = sanitize_db_error(e1)
    assert "secret" not in masked
    assert "postgresql://***" in masked

    e2 = RuntimeError("canceling statement due to statement timeout")
    assert "超时" in sanitize_db_error(e2)
