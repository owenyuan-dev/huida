"""Text2SQL AST 只读安全校验器（Week 1 核心手写练习，面试高频必问）。

设计要求（请补全租户自动注入并写满 12+ 条单元测试，覆盖正常查询与各类 SQL 注入绕过）：
1. 使用 sqlglot 解析 Postgres SQL AST，拒绝语法错误或无法解析的语句；
2. 禁止多语句分号拼接（如 `SELECT 1; DROP TABLE orders;`）；
3. 顶层语句必须是 `exp.Select`（允许带 CTE 的 SELECT，但禁止任何 INSERT/UPDATE/DELETE/DROP/ALTER/TRUNCATE/GRANT/COPY）；
4. 校验表名白名单（仅允许查询 `tenants`, `products`, `orders`，禁止访问 `pg_catalog` / `information_schema` / `qa_logs` / `approval_tasks`）；
5. 强制校验租户隔离或自动重写注入 `WHERE tenant_id = :tenant_id` 与默认 `LIMIT 100` 防止全表扫爆内存。
"""

from __future__ import annotations

from dataclasses import dataclass

import sqlglot
from sqlglot import exp

ALLOWED_TABLES = {"tenants", "products", "orders"}
FORBIDDEN_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Command,
    exp.Grant,
    exp.Copy,
)


@dataclass(frozen=True)
class SqlValidationResult:
    ok: bool
    normalized_sql: str = ""
    reason: str = ""


def validate_readonly_sql(raw_sql: str, *, max_limit: int = 100) -> SqlValidationResult:
    """校验并规范化 LLM 生成的只读查询 SQL。"""
    cleaned = raw_sql.strip().rstrip(";")
    if not cleaned:
        return SqlValidationResult(ok=False, reason="SQL 为空")

    try:
        statements = sqlglot.parse(cleaned, read="postgres")
    except sqlglot.errors.ParseError as exc:
        return SqlValidationResult(ok=False, reason=f"SQL 语法解析失败: {exc}")

    if len(statements) != 1 or statements[0] is None:
        return SqlValidationResult(ok=False, reason="禁止执行多条 SQL 语句")

    ast = statements[0]
    if not isinstance(ast, exp.Select):
        return SqlValidationResult(ok=False, reason="仅允许执行 SELECT 只读查询")

    for forbidden in FORBIDDEN_EXPRESSIONS:
        if ast.find(forbidden) is not None:
            return SqlValidationResult(ok=False, reason=f"检测到禁止的 SQL 操作: {forbidden.__name__}")

    # 校验引用表名白名单（排除 CTE 别名）
    cte_names = {cte.alias_or_name.lower() for cte in ast.find_all(exp.CTE)}
    for table in ast.find_all(exp.Table):
        table_name = table.name.lower()
        if table_name in cte_names:
            continue
        if table_name not in ALLOWED_TABLES:
            return SqlValidationResult(ok=False, reason=f"不允许查询的表: {table_name}")

    # 若未显式指定 LIMIT，自动补上上限防止 OOM
    if ast.args.get("limit") is None:
        ast = ast.limit(max_limit)

    return SqlValidationResult(ok=True, normalized_sql=ast.sql(dialect="postgres"))
