"""Safe Text2SQL 异步只读执行器（readonly_analyst 连接池 + sql_guard 校验 + 脱敏错误自愈重试）。"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Protocol

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from huida.config import Settings
from huida.text2sql.schema_prompt import build_text2sql_messages
from huida.text2sql.sql_guard import validate_readonly_sql

logger = logging.getLogger(__name__)

_SQL_FENCE_RE = re.compile(r"```(?:sql)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)


class SqlGeneratorProtocol(Protocol):
    async def generate_sql(self, messages: list[dict[str, str]]) -> str: ...


class SqlRunnerProtocol(Protocol):
    async def execute_readonly(self, sql: str, *, timeout_ms: int) -> list[dict[str, Any]]: ...


@dataclass(frozen=True)
class Text2SQLResult:
    ok: bool
    sql: str = ""
    rows: list[dict[str, Any]] = field(default_factory=list)
    retries: int = 0
    error: str = ""
    blocked_by_guard: bool = False


def extract_sql_text(raw_output: str) -> str:
    """从 LLM 输出中提取纯 SQL（剥离 markdown 代码围栏）。"""
    text = (raw_output or "").strip()
    match = _SQL_FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    return text


def _json_safe_row(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        if isinstance(v, Decimal):
            out[k] = float(v)
        elif isinstance(v, (datetime, date)):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


def sanitize_db_error(exc: Exception) -> str:
    """将数据库异常脱敏为可供 LLM 自愈或前端展示的安全简短提示，严禁泄露连接串、密码与堆栈。"""
    msg = str(exc).splitlines()[0] if str(exc) else exc.__class__.__name__
    msg = re.sub(r"postgres(?:ql)?://\S+", "postgresql://***", msg, flags=re.IGNORECASE)
    msg = re.sub(r"password\s*=\s*\S+", "password=***", msg, flags=re.IGNORECASE)
    if "statement timeout" in msg.lower() or "canceling statement" in msg.lower():
        return "查询执行超时，请缩小查询范围或增加过滤条件"
    if "permission denied" in msg.lower():
        return "当前只读账号无权访问该数据对象"
    return msg[:220]


class ReadonlyPostgresRunner:
    """基于 readonly_analyst 角色的专用异步只读连接池，强制 READ ONLY + statement_timeout。"""

    def __init__(self, readonly_database_url: str, *, max_size: int = 8) -> None:
        self.readonly_database_url = readonly_database_url
        self._pool = AsyncConnectionPool(
            conninfo=readonly_database_url,
            min_size=1,
            max_size=max_size,
            open=False,
        )
        self._opened = False
        self._open_lock = asyncio.Lock()

    async def open(self) -> None:
        if self._opened:
            return
        async with self._open_lock:
            if not self._opened:
                await self._pool.open(wait=True)
                self._opened = True

    async def close(self) -> None:
        async with self._open_lock:
            if self._opened:
                await self._pool.close()
                self._opened = False

    async def execute_readonly(self, sql: str, *, timeout_ms: int = 5000) -> list[dict[str, Any]]:
        if not self._opened:
            await self.open()
        safe_timeout = max(500, min(30_000, int(timeout_ms)))
        async with self._pool.connection() as conn:
            async with conn.transaction():
                await conn.execute("SET LOCAL TRANSACTION READ ONLY")
                await conn.execute(f"SET LOCAL statement_timeout = '{safe_timeout}ms'")
                async with conn.cursor(row_factory=dict_row) as cur:
                    await cur.execute(sql)
                    rows = await cur.fetchall()
        return [_json_safe_row(dict(r)) for r in rows]


class Text2SQLExecutor:
    """Text2SQL 完整闭环：LLM 生成 → AST 安全重写校验 → 只读执行 → 最多 2 次错误自愈重试。"""

    def __init__(
        self,
        *,
        settings: Settings,
        generator: SqlGeneratorProtocol,
        runner: SqlRunnerProtocol | None = None,
        max_retries: int = 2,
        max_limit: int = 100,
    ) -> None:
        self.settings = settings
        self.generator = generator
        self.runner = runner or ReadonlyPostgresRunner(settings.readonly_database_url)
        self.max_retries = max(0, min(3, int(max_retries)))
        self.max_limit = max(1, int(max_limit))

    async def run(
        self,
        question: str,
        *,
        allowed_departments: Sequence[str],
    ) -> Text2SQLResult:
        depts = [str(d).strip() for d in allowed_departments if str(d).strip()]
        if not depts:
            return Text2SQLResult(
                ok=False,
                retries=0,
                error="缺少部门权限上下文（allowed_departments 不能为空）",
                blocked_by_guard=True,
            )
        previous_sql = ""
        previous_error = ""
        last_blocked = False

        for attempt in range(self.max_retries + 1):
            messages = build_text2sql_messages(
                question,
                allowed_departments=depts,
                previous_sql=previous_sql,
                previous_error=previous_error,
            )
            try:
                raw_sql = extract_sql_text(await self.generator.generate_sql(messages))
            except Exception as exc:
                logger.warning("Text2SQL LLM generation failed on attempt %d: %s", attempt + 1, exc)
                return Text2SQLResult(
                    ok=False,
                    retries=attempt,
                    error="SQL 生成服务暂时不可用，请稍后重试",
                )

            guard = validate_readonly_sql(
                raw_sql,
                allowed_departments=depts,
                max_limit=self.max_limit,
            )
            if not guard.ok:
                previous_sql = raw_sql
                previous_error = guard.reason
                last_blocked = True
                logger.info(
                    "Text2SQL guard blocked attempt %d/%d: %s",
                    attempt + 1,
                    self.max_retries + 1,
                    guard.reason,
                )
                continue

            last_blocked = False
            try:
                rows = await self.runner.execute_readonly(
                    guard.normalized_sql,
                    timeout_ms=self.settings.sql_statement_timeout_ms,
                )
                return Text2SQLResult(
                    ok=True,
                    sql=guard.normalized_sql,
                    rows=rows,
                    retries=attempt,
                )
            except Exception as exc:
                sanitized = sanitize_db_error(exc)
                previous_sql = guard.normalized_sql
                previous_error = sanitized
                logger.warning(
                    "Text2SQL execution failed on attempt %d/%d: %s",
                    attempt + 1,
                    self.max_retries + 1,
                    sanitized,
                )

        return Text2SQLResult(
            ok=False,
            sql="" if last_blocked else previous_sql,
            retries=self.max_retries,
            error=previous_error or "SQL 校验或执行失败",
            blocked_by_guard=last_blocked,
        )
