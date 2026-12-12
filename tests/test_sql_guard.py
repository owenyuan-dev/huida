"""Text2SQL AST 只读安全校验单元测试（v2 Agent 安全护栏基线）。"""

from __future__ import annotations

from kb_qa.text2sql.sql_guard import validate_readonly_sql


def test_sql_guard_allows_valid_select_and_injects_limit() -> None:
    res = validate_readonly_sql("SELECT order_no, total_amount FROM orders WHERE tenant_id = 1")
    assert res.ok is True
    assert "LIMIT 100" in res.normalized_sql


def test_sql_guard_allows_cte_select() -> None:
    sql = """
    WITH recent_orders AS (
        SELECT channel, total_amount FROM orders WHERE tenant_id = 1
    )
    SELECT channel, SUM(total_amount) FROM recent_orders GROUP BY channel
    """
    res = validate_readonly_sql(sql)
    assert res.ok is True


def test_sql_guard_blocks_multi_statement_and_ddl() -> None:
    res = validate_readonly_sql("SELECT 1 FROM orders; DROP TABLE orders;")
    assert res.ok is False
    assert "多条" in res.reason


def test_sql_guard_blocks_non_whitelist_tables() -> None:
    res_sys = validate_readonly_sql("SELECT rolname FROM pg_catalog.pg_roles")
    assert res_sys.ok is False
    assert "不允许查询的表" in res_sys.reason

    res_audit = validate_readonly_sql("SELECT * FROM qa_logs")
    assert res_audit.ok is False
    assert "不允许查询的表" in res_audit.reason
