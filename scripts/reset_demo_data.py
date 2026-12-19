#!/usr/bin/env python3
"""HU-66 一键恢复演示态：订单状态、审批单与演示知识库。"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent.parent
ORDER_STATUS = {
    "ORD-20261201-001": "completed",
    "ORD-20261203-002": "shipped",
    "ORD-20261205-003": "paid",
    "ORD-20261207-004": "completed",
    "ORD-20261208-005": "shipped",
    "ORD-20261210-006": "paid",
    "ORD-20261202-101": "completed",
    "ORD-20261204-102": "shipped",
    "ORD-20261209-104": "paid",
}


def reset_business_state(database_url: str) -> None:
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("DELETE FROM approval_tasks")
        for order_no, status in ORDER_STATUS.items():
            conn.execute(
                """
                UPDATE orders
                SET status = %s, previous_status = '', refund_reason = '', updated_at = NOW()
                WHERE order_no = %s
                """,
                (status, order_no),
            )
    print("[OK] orders + approvals reset to demo baseline")


def reset_knowledge(base_url: str, admin_key: str) -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    from stub_rag_e2e import run as seed_knowledge  # noqa: PLC0415

    summary = seed_knowledge(base_url, admin_key)
    print(f"[OK] demo knowledge reset: {summary['retrieval']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset Huida demo data")
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", ""))
    parser.add_argument("--rag-api-url", default=os.getenv("RAG_API_BASE_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--admin-key", default=os.getenv("ADMIN_API_KEY", ""))
    parser.add_argument("--skip-knowledge", action="store_true", help="仅重置订单与审批，不重新灌入演示知识库")
    args = parser.parse_args()

    if not args.database_url:
        print("[FAIL] DATABASE_URL 未设置", file=sys.stderr)
        raise SystemExit(1)
    reset_business_state(args.database_url)
    if not args.skip_knowledge:
        reset_knowledge(args.rag_api_url, args.admin_key)
    print("[OK] demo data reset completed")


if __name__ == "__main__":
    main()
