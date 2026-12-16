"""Text2SQL AST 只读与部门权限纵深防御校验器（Phase 1 核心安全护栏）。

纵深防御六重防线：
1. 使用 sqlglot 解析 PostgreSQL SQL AST，拒绝空 SQL、语法错误、无表查询与多语句堆叠（`;`）；
2. 顶层仅允许 `SELECT` 或只读集合查询（`UNION` / `INTERSECT` / `EXCEPT`，各分支均为 `SELECT`）；
3. 禁止一切写/DDL/锁表/导出节点（INSERT/UPDATE/DELETE/DROP/ALTER/CREATE/COPY/GRANT/INTO/LOCK 等）
   与高危内置函数（全量禁止 `pg_*` / `lo_*` / `dblink*` / `*_to_xml*` 及指纹探测函数）；
4. 表名白名单仅允许 `departments`, `products`, `orders`，禁止 CTE 与白名单表同名遮蔽，
   拒绝一切非 `public` schema 及敏感系统/审计/审批表（`qa_logs` / `approval_tasks` / `documents`）；
5. 强制部门数据权限重写（`allowed_departments` 必填，拒绝 Fail-Open）：对非管理员角色遍历全部 `SELECT`
   （含主查询、括号包裹 JOIN、CTE、子查询、UNION 分支），将原 `WHERE` 括弧包裹后 `AND` 注入
   `department_code IN (...)`（`departments` 表注入 `code IN (...)`），并校验所有真实表均被覆盖；
6. 强制 `LIMIT` 上限钳制（缺失则补 `LIMIT max_limit`，超限或 `LIMIT ALL` 则钳制为 `max_limit`）。
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

import sqlglot
from sqlglot import exp

ALLOWED_TABLES = {"departments", "products", "orders"}
ALLOWED_SCHEMAS = {"", "public"}
DEPT_CODE_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")

FORBIDDEN_EXPRESSIONS: tuple[type[exp.Expression], ...] = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Command,
    exp.Grant,
    exp.Copy,
    exp.Into,
    exp.Lock,
    exp.Merge,
    exp.TruncateTable,
    exp.Set,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
)

FORBIDDEN_EXACT_FUNCTIONS = {
    "current_setting",
    "set_config",
    "version",
    "current_version",
    "currentversion",
    "current_user",
    "currentuser",
    "session_user",
    "sessionuser",
    "current_schema",
    "current_schemas",
    "current_database",
    "inet_server_addr",
    "inet_server_port",
    "inet_client_addr",
    "txid_current",
}

FORBIDDEN_FUNCTION_PREFIXES = ("pg_", "lo_", "dblink")


@dataclass(frozen=True)
class SqlValidationResult:
    ok: bool
    normalized_sql: str = ""
    reason: str = ""


def _is_forbidden_function_name(name: str) -> bool:
    lowered = (name or "").strip().lower()
    if not lowered:
        return False
    if lowered in FORBIDDEN_EXACT_FUNCTIONS:
        return True
    if any(lowered.startswith(prefix) for prefix in FORBIDDEN_FUNCTION_PREFIXES):
        return True
    if "_to_xml" in lowered or "xmlschema" in lowered:
        return True
    return False


def _sanitize_departments(allowed_departments: Sequence[str] | None) -> tuple[bool, list[str], str]:
    if not allowed_departments:
        return False, [], "缺少部门权限上下文（allowed_departments 不能为空）"
    cleaned: list[str] = []
    for item in allowed_departments:
        code = str(item).strip()
        if not code:
            continue
        if code == "*":
            return True, ["*"], ""
        if not DEPT_CODE_PATTERN.match(code):
            return False, [], f"非法部门编码: {code}"
        if code not in cleaned:
            cleaned.append(code)
    if not cleaned:
        return False, [], "有效部门权限集合为空"
    return True, cleaned, ""


def _is_readonly_query_root(node: exp.Expression) -> bool:
    if isinstance(node, exp.Select):
        return True
    if isinstance(node, exp.SetOperation):
        return _is_readonly_query_root(node.this) and _is_readonly_query_root(node.expression)
    return False


def _collect_tables_from_source(
    node: exp.Expression | None,
    cte_names: set[str],
    out: list[tuple[exp.Table, str, str]],
) -> None:
    """递归提取当前 SELECT 词法作用域内的真实业务表（支持括号包裹 JOIN，不跨入嵌套 SELECT 子查询）。"""
    if node is None or isinstance(node, (exp.Select, exp.Union)):
        return
    if isinstance(node, exp.Table):
        tname = node.name.lower()
        schema_name = (node.db or "").lower()
        # 仅当无显式 schema 且命中 CTE 名称时视为 CTE 引用
        if not (not schema_name and tname in cte_names) and tname in ALLOWED_TABLES:
            qualifier = node.alias.strip() if node.alias else node.name
            out.append((node, tname, qualifier))
        for j in node.args.get("joins") or []:
            _collect_tables_from_source(j, cte_names, out)
        return
    if isinstance(node, exp.Subquery):
        # 括号包裹的表/JOIN（如 FROM (orders JOIN products ON ...)）：node.this 非 Select/Union
        if not isinstance(node.this, (exp.Select, exp.Union)):
            _collect_tables_from_source(node.this, cte_names, out)
            for j in node.args.get("joins") or []:
                if isinstance(j, exp.Join):
                    _collect_tables_from_source(j.this, cte_names, out)
        return
    if isinstance(node, exp.Paren):
        _collect_tables_from_source(node.this, cte_names, out)
        return
    if isinstance(node, exp.Join):
        _collect_tables_from_source(node.this, cte_names, out)
        return
    # 兜底：若存在其他包装表达式（如 TableAlias），递归检查其直接子节点但不跨入 Select/Union
    for child in node.iter_expressions():
        _collect_tables_from_source(child, cte_names, out)


def _direct_tables_in_select(
    select: exp.Select, cte_names: set[str]
) -> list[tuple[exp.Table, str, str]]:
    refs: list[tuple[exp.Table, str, str]] = []
    from_clause = select.args.get("from_") or select.args.get("from")
    if isinstance(from_clause, exp.From):
        _collect_tables_from_source(from_clause.this, cte_names, refs)
    for join in select.args.get("joins") or []:
        if isinstance(join, exp.Join):
            _collect_tables_from_source(join.this, cte_names, refs)
    return refs


def _build_department_predicate(table_name: str, qualifier: str, departments: list[str]) -> exp.In:
    col_name = "code" if table_name == "departments" else "department_code"
    column = exp.column(col_name, table=qualifier)
    literals = [exp.Literal.string(dept) for dept in departments]
    return exp.In(this=column, expressions=literals)


def _inject_department_filters(
    ast: exp.Expression,
    cte_names: set[str],
    departments: list[str],
) -> set[int]:
    """为所有 SELECT 作用域注入部门过滤谓词，返回已被覆盖的 exp.Table 对象 id 集合。"""
    covered_table_ids: set[int] = set()
    if "*" in departments:
        for table in ast.find_all(exp.Table):
            covered_table_ids.add(id(table))
        return covered_table_ids

    for select in ast.find_all(exp.Select):
        refs = _direct_tables_in_select(select, cte_names)
        if not refs:
            continue
        predicates: list[exp.Expression] = []
        for table_node, tname, qualifier in refs:
            covered_table_ids.add(id(table_node))
            predicates.append(_build_department_predicate(tname, qualifier, departments))

        combined_scope: exp.Expression = predicates[0]
        for pred in predicates[1:]:
            combined_scope = exp.and_(combined_scope, pred)

        existing_where = select.args.get("where")
        if isinstance(existing_where, exp.Where) and existing_where.this is not None:
            # 必须在原 AST 节点上包裹，避免 copy 导致后续 covered_table_ids 身份校验失效
            wrapped_existing = exp.Paren(this=existing_where.this)
            existing_where.set("this", exp.and_(wrapped_existing, exp.Paren(this=combined_scope)))
        else:
            select.set("where", exp.Where(this=combined_scope))
    return covered_table_ids


def _clamp_limit(ast: exp.Query, max_limit: int) -> exp.Query:
    safe_cap = max(1, int(max_limit))
    limit_node = ast.args.get("limit")
    if limit_node is None:
        return ast.limit(safe_cap)

    expr = limit_node.expression
    if isinstance(expr, exp.Literal) and expr.is_int:
        try:
            val = int(expr.this)
        except ValueError:
            val = safe_cap + 1
        if 1 <= val <= safe_cap:
            return ast
    return ast.limit(safe_cap)


def validate_readonly_sql(
    raw_sql: str,
    *,
    allowed_departments: Sequence[str],
    max_limit: int = 100,
) -> SqlValidationResult:
    """校验并重写 LLM 生成的只读查询 SQL（强制白名单、部门数据范围注入与 LIMIT 钳制；Fail-Closed）。"""
    ok_dept, departments, dept_err = _sanitize_departments(allowed_departments)
    if not ok_dept:
        return SqlValidationResult(ok=False, reason=dept_err)

    cleaned = (raw_sql or "").strip().rstrip(";").strip()
    if not cleaned:
        return SqlValidationResult(ok=False, reason="SQL 为空")

    try:
        statements = sqlglot.parse(cleaned, read="postgres")
    except sqlglot.errors.ParseError as exc:
        return SqlValidationResult(ok=False, reason=f"SQL 语法解析失败: {exc}")

    if len(statements) != 1 or statements[0] is None:
        return SqlValidationResult(ok=False, reason="禁止执行多条 SQL 语句")

    ast = statements[0]
    if not isinstance(ast, exp.Query) or not _is_readonly_query_root(ast):
        return SqlValidationResult(ok=False, reason="仅允许执行 SELECT 只读查询")

    for forbidden in FORBIDDEN_EXPRESSIONS:
        if ast.find(forbidden) is not None:
            return SqlValidationResult(ok=False, reason=f"检测到禁止的 SQL 操作: {forbidden.__name__}")

    # 禁止高危内置函数（防 XML 导出绕过 / 时间盲注 / 读写宿主机文件 / 外部连接 / 配置指纹）
    for func in ast.find_all(exp.Func):
        for cand in (
            func.sql_name() or "",
            func.name or "",
            getattr(func, "key", "") or "",
        ):
            if _is_forbidden_function_name(cand):
                return SqlValidationResult(ok=False, reason=f"检测到禁止的函数调用: {cand.lower()}")
    for anon in ast.find_all(exp.Anonymous):
        if _is_forbidden_function_name(anon.name or ""):
            return SqlValidationResult(ok=False, reason=f"检测到禁止的函数调用: {(anon.name or '').lower()}")

    # 禁止 CTE 名称遮蔽真实白名单业务表（防止 WITH orders AS (...) 绕过部门过滤）
    cte_names = {cte.alias_or_name.lower() for cte in ast.find_all(exp.CTE)}
    shadowed = cte_names & ALLOWED_TABLES
    if shadowed:
        return SqlValidationResult(
            ok=False,
            reason=f"禁止 CTE 使用与业务表同名的遮蔽别名: {', '.join(sorted(shadowed))}",
        )

    # 校验引用表名白名单与 schema，并记录全部真实表节点
    real_tables: list[exp.Table] = []
    for table in ast.find_all(exp.Table):
        table_name = table.name.lower()
        schema_name = (table.db or "").lower()
        catalog_name = (table.catalog or "").lower()
        if catalog_name:
            return SqlValidationResult(ok=False, reason=f"禁止跨库查询: {catalog_name}.{table_name}")
        if table_name in cte_names and not schema_name:
            continue
        if schema_name not in ALLOWED_SCHEMAS:
            return SqlValidationResult(ok=False, reason=f"不允许查询的表: {schema_name}.{table_name}")
        if table_name not in ALLOWED_TABLES:
            return SqlValidationResult(ok=False, reason=f"不允许查询的表: {table_name}")
        real_tables.append(table)

    if not real_tables:
        return SqlValidationResult(ok=False, reason="仅允许针对白名单业务表执行查询，禁止无表查询")

    # 注入前先验证所有真实业务表都位于可被遍历注入的 SELECT 作用域（Fail-Closed）。
    # 注入过程会重建部分 AST 节点，因此不能依赖注入后的对象 id 做身份比对。
    if "*" not in departments:
        coverable_ids: set[int] = set()
        for select in ast.find_all(exp.Select):
            for table_node, _tname, _qualifier in _direct_tables_in_select(select, cte_names):
                coverable_ids.add(id(table_node))
        uncovered = [t.name for t in real_tables if id(t) not in coverable_ids]
        if uncovered:
            return SqlValidationResult(
                ok=False,
                reason=f"存在无法安全注入部门权限过滤的表引用: {', '.join(uncovered)}",
            )

    _inject_department_filters(ast, cte_names, departments)

    # 强制 LIMIT 上限钳制
    ast = _clamp_limit(ast, max_limit=max_limit)

    return SqlValidationResult(ok=True, normalized_sql=ast.sql(dialect="postgres"))
