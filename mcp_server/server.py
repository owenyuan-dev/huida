"""独立业务 MCP Server（Week 4 接入 LangGraph Multi-Agent）。

运行方式：
    uv run python mcp_server/server.py
"""

from __future__ import annotations

import os
from typing import Any

import psycopg
from mcp.server.fastmcp import FastMCP
from psycopg.rows import dict_row

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://huida:huida_dev_only@127.0.0.1:5433/huida",
)

mcp = FastMCP("huida-biz-tools", host="127.0.0.1", port=int(os.getenv("MCP_PORT", "8020")))


@mcp.tool()
def get_order_detail(order_no: str, tenant_id: int) -> dict[str, Any]:
    """按订单号与租户 ID 查询订单详情与关联商品信息（严格校验租户隔离）。"""
    sql = """
        SELECT o.order_no, o.customer_name, o.channel, o.quantity, o.total_amount, o.status,
               o.created_at, p.sku_code, p.name AS product_name, p.requires_prescription
        FROM orders o
        JOIN products p ON p.id = o.product_id
        WHERE o.order_no = %s AND o.tenant_id = %s
    """
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        row = conn.execute(sql, (order_no.strip(), tenant_id)).fetchone()
    if not row:
        return {"found": False, "message": f"未在当前租户下找到订单 {order_no}"}
    row["total_amount"] = float(row["total_amount"])
    row["created_at"] = row["created_at"].isoformat()
    return {"found": True, "order": row}


@mcp.tool()
def check_inventory(keyword: str, tenant_id: int) -> list[dict[str, Any]]:
    """按关键词查询当前租户商品/药品库存与处方药标识。"""
    sql = """
        SELECT sku_code, name, category, price, stock, requires_prescription
        FROM products
        WHERE tenant_id = %s AND (name ILIKE %s OR sku_code ILIKE %s OR category ILIKE %s)
        ORDER BY stock ASC
        LIMIT 20
    """
    pattern = f"%{keyword.strip()}%"
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        rows = conn.execute(sql, (tenant_id, pattern, pattern, pattern)).fetchall()
    for r in rows:
        r["price"] = float(r["price"])
    return rows


@mcp.tool()
def create_refund_draft(order_no: str, tenant_id: int, reason: str) -> dict[str, Any]:
    """生成退款草稿并判断是否触发高危人工审批（Human-in-the-loop）。

    注意：此处不做直接扣款或写死状态，由 LangGraph 结合金额阈值触发 interrupt() 人工确认。
    """
    detail = get_order_detail(order_no=order_no, tenant_id=tenant_id)
    if not detail.get("found"):
        return {"ok": False, "error": detail["message"]}
    order = detail["order"]
    threshold = float(os.getenv("REFUND_HITL_THRESHOLD_YUAN", "200.0"))
    amount = float(order["total_amount"])
    return {
        "ok": True,
        "order_no": order_no,
        "amount": amount,
        "reason": reason,
        "requires_human_approval": amount >= threshold,
        "threshold": threshold,
    }


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
