"""T1.7 Text2SQL AST 只读与部门权限纵深防御安全单测（23 条正反向用例）。"""

from __future__ import annotations

import pytest

from huida.text2sql.sql_guard import validate_readonly_sql


def test_01_allows_valid_select_and_injects_department_and_limit() -> None:
    res = validate_readonly_sql(
        "SELECT order_no, total_amount FROM orders",
        allowed_departments=["ops_dept"],
    )
    assert res.ok is True
    assert "orders.department_code IN ('ops_dept')" in res.normalized_sql
    assert "LIMIT 100" in res.normalized_sql


def test_02_admin_wildcard_skips_department_filter_but_keeps_limit() -> None:
    res = validate_readonly_sql(
        "SELECT order_no, total_amount FROM orders",
        allowed_departments=["*"],
    )
    assert res.ok is True
    assert "department_code IN" not in res.normalized_sql
    assert "LIMIT 100" in res.normalized_sql


def test_03_or_1_eq_1_bypass_is_neutralized_by_parentheses() -> None:
    res = validate_readonly_sql(
        "SELECT order_no, total_amount FROM orders WHERE status = 'paid' OR 1 = 1",
        allowed_departments=["ops_dept"],
    )
    assert res.ok is True
    # 原 WHERE 条件必须被括号包裹后再 AND 部门过滤，防止 OR 优先级逃逸
    assert "(status = 'paid' OR 1 = 1) AND (orders.department_code IN ('ops_dept'))" in res.normalized_sql


def test_04_forged_cross_department_where_is_constrained() -> None:
    res = validate_readonly_sql(
        "SELECT order_no FROM orders WHERE department_code = 'finance_dept'",
        allowed_departments=["ops_dept"],
    )
    assert res.ok is True
    assert "(department_code = 'finance_dept') AND (orders.department_code IN ('ops_dept'))" in res.normalized_sql


def test_05_join_with_aliases_injects_scope_on_both_tables() -> None:
    sql = """
    SELECT o.order_no, p.name, o.total_amount
    FROM orders o
    JOIN products p ON p.id = o.product_id
    """
    res = validate_readonly_sql(sql, allowed_departments=["ops_dept", "rd_dept"])
    assert res.ok is True
    assert "o.department_code IN ('ops_dept', 'rd_dept')" in res.normalized_sql
    assert "p.department_code IN ('ops_dept', 'rd_dept')" in res.normalized_sql


def test_06_cte_select_injects_scope_inside_cte_without_blocking_cte_alias() -> None:
    sql = """
    WITH recent_orders AS (
        SELECT channel, total_amount FROM orders
    )
    SELECT channel, SUM(total_amount) AS gmv FROM recent_orders GROUP BY channel
    """
    res = validate_readonly_sql(sql, allowed_departments=["ops_dept"])
    assert res.ok is True
    assert "orders.department_code IN ('ops_dept')" in res.normalized_sql


def test_07_subquery_and_union_branches_all_receive_department_scope() -> None:
    sql = """
    SELECT order_no AS ref_id FROM orders
    UNION ALL
    SELECT sku_code AS ref_id FROM products
    """
    res = validate_readonly_sql(sql, allowed_departments=["rd_dept"])
    assert res.ok is True
    assert "orders.department_code IN ('rd_dept')" in res.normalized_sql
    assert "products.department_code IN ('rd_dept')" in res.normalized_sql


def test_08_departments_table_uses_code_column_for_scope() -> None:
    res = validate_readonly_sql(
        "SELECT code, name FROM departments",
        allowed_departments=["ops_dept"],
    )
    assert res.ok is True
    assert "departments.code IN ('ops_dept')" in res.normalized_sql


def test_09_clamps_excessive_and_all_limit_to_max_limit() -> None:
    res_big = validate_readonly_sql(
        "SELECT order_no FROM orders LIMIT 999999",
        allowed_departments=["*"],
        max_limit=50,
    )
    assert res_big.ok is True
    assert "LIMIT 50" in res_big.normalized_sql

    res_all = validate_readonly_sql(
        "SELECT order_no FROM orders LIMIT ALL",
        allowed_departments=["*"],
        max_limit=50,
    )
    assert res_all.ok is True
    assert "LIMIT 50" in res_all.normalized_sql

    res_small = validate_readonly_sql(
        "SELECT order_no FROM orders LIMIT 10",
        allowed_departments=["*"],
        max_limit=50,
    )
    assert res_small.ok is True
    assert "LIMIT 10" in res_small.normalized_sql


def test_10_blocks_empty_and_malformed_sql() -> None:
    assert validate_readonly_sql("   ", allowed_departments=["ops_dept"]).ok is False
    assert validate_readonly_sql("SELECT FROM WHERE ???", allowed_departments=["ops_dept"]).ok is False


def test_11_blocks_multi_statement_stacked_injection() -> None:
    res = validate_readonly_sql(
        "SELECT 1 FROM orders; DROP TABLE orders;",
        allowed_departments=["ops_dept"],
    )
    assert res.ok is False
    assert "多条" in res.reason


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DROP TABLE orders",
        "DELETE FROM orders WHERE order_no = 'ORD-1'",
        "UPDATE orders SET status = 'refunded'",
        "INSERT INTO orders (order_no) VALUES ('X')",
        "ALTER TABLE orders ADD COLUMN hack TEXT",
        "TRUNCATE TABLE orders",
        "COPY orders TO '/tmp/dump.csv'",
        "GRANT ALL ON orders TO public",
    ],
)
def test_12_blocks_all_dml_and_ddl_statements(bad_sql: str) -> None:
    res = validate_readonly_sql(bad_sql, allowed_departments=["*"])
    assert res.ok is False


def test_13_blocks_writable_cte_data_modifying_subquery() -> None:
    sql = """
    WITH deleted AS (
        DELETE FROM orders RETURNING *
    )
    SELECT * FROM deleted
    """
    res = validate_readonly_sql(sql, allowed_departments=["*"])
    assert res.ok is False
    assert "禁止" in res.reason


def test_14_blocks_select_into_and_for_update_locks() -> None:
    res_into = validate_readonly_sql(
        "SELECT * INTO temp_leak FROM orders",
        allowed_departments=["*"],
    )
    assert res_into.ok is False

    res_lock = validate_readonly_sql(
        "SELECT * FROM orders FOR UPDATE",
        allowed_departments=["*"],
    )
    assert res_lock.ok is False


def test_15_blocks_non_whitelist_and_system_schema_tables() -> None:
    for sql in (
        "SELECT rolname FROM pg_catalog.pg_roles",
        "SELECT table_name FROM information_schema.tables",
        "SELECT * FROM qa_logs",
        "SELECT * FROM approval_tasks",
        "SELECT * FROM documents",
    ):
        res = validate_readonly_sql(sql, allowed_departments=["*"])
        assert res.ok is False
        assert "不允许查询的表" in res.reason


def test_16_blocks_dangerous_postgres_functions() -> None:
    for sql in (
        "SELECT pg_sleep(10) FROM orders",
        "SELECT pg_read_file('/etc/passwd') FROM orders",
        "SELECT current_setting('is_superuser') FROM orders",
        "SELECT dblink('dbname=huida', 'SELECT 1') FROM orders",
        "SELECT version() FROM orders",
    ):
        res = validate_readonly_sql(sql, allowed_departments=["*"])
        assert res.ok is False
        assert "禁止的函数" in res.reason


def test_17_blocks_missing_or_invalid_department_scope() -> None:
    assert validate_readonly_sql("SELECT * FROM orders", allowed_departments=[]).ok is False
    assert (
        validate_readonly_sql(
            "SELECT * FROM orders",
            allowed_departments=["ops_dept' OR '1'='1"],
        ).ok
        is False
    )


def test_18_allows_public_schema_prefix_on_whitelisted_table() -> None:
    res = validate_readonly_sql(
        "SELECT order_no FROM public.orders",
        allowed_departments=["ops_dept"],
    )
    assert res.ok is True
    assert "orders.department_code IN ('ops_dept')" in res.normalized_sql


def test_19_blocks_cte_shadowing_business_table_bypass() -> None:
    for sql in (
        "WITH orders AS (SELECT * FROM public.orders) SELECT * FROM orders",
        "WITH products AS (SELECT 1) SELECT * FROM public.products",
    ):
        res = validate_readonly_sql(sql, allowed_departments=["ops_dept"])
        assert res.ok is False
        assert "遮蔽" in res.reason


def test_20_blocks_xml_export_pg_prefix_and_tableless_queries() -> None:
    for sql in (
        "SELECT table_to_xml('orders', true, false, '')",
        "SELECT query_to_xml_and_xmlschema('SELECT * FROM orders', true, false, '')",
        "SELECT pg_sleep_for('5 seconds') FROM orders",
        "SELECT 1",
    ):
        res = validate_readonly_sql(sql, allowed_departments=["ops_dept"])
        assert res.ok is False


def test_21_handles_parenthesized_join_and_requires_allowed_departments() -> None:
    res = validate_readonly_sql(
        "SELECT orders.order_no, products.name FROM (orders JOIN products ON orders.product_id = products.id)",
        allowed_departments=["ops_dept"],
    )
    assert res.ok is True
    assert "orders.department_code IN ('ops_dept')" in res.normalized_sql
    assert "products.department_code IN ('ops_dept')" in res.normalized_sql

    with pytest.raises(TypeError):
        validate_readonly_sql("SELECT order_no FROM orders")  # type: ignore[call-arg]


def test_22_intersect_and_except_are_supported_and_scoped() -> None:
    for keyword in ("INTERSECT", "EXCEPT"):
        res = validate_readonly_sql(
            f"SELECT order_no FROM orders {keyword} SELECT order_no FROM orders",
            allowed_departments=["ops_dept"],
        )
        assert res.ok is True, res.reason
        assert res.normalized_sql.count("orders.department_code IN ('ops_dept')") == 2


def test_23_in_subquery_on_departments_gets_scoped_without_false_positive() -> None:
    res = validate_readonly_sql(
        "SELECT order_no FROM orders WHERE department_code IN (SELECT code FROM departments)",
        allowed_departments=["ops_dept"],
    )
    assert res.ok is True, res.reason
    assert "departments.code IN ('ops_dept')" in res.normalized_sql
    assert "orders.department_code IN ('ops_dept')" in res.normalized_sql
