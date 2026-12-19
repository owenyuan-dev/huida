#!/usr/bin/env python3
"""HU-32 跨角色 HITL E2E：员工发起大额退款 → 主管批准/驳回 → 员工轮询看到终态答复。"""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

import httpx


def _fail(message: str) -> None:
    print(f"[FAIL] {message}", file=sys.stderr)
    raise SystemExit(1)


def _login(client: httpx.Client, gateway_url: str, username: str, password: str) -> str:
    resp = client.post(
        f"{gateway_url}/api/gateway/auth/login",
        json={"username": username, "password": password},
    )
    if resp.status_code != 200:
        _fail(f"登录 {username} 失败：HTTP {resp.status_code} {resp.text[:200]}")
    token = str(resp.json().get("token") or "")
    if not token:
        _fail(f"登录 {username} 未返回 token")
    return token


def _parse_sse(lines: list[str]) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    event = "message"
    data_lines: list[str] = []

    def flush() -> None:
        nonlocal event, data_lines
        if not data_lines:
            event = "message"
            return
        raw = "\n".join(data_lines).strip()
        data_lines = []
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"raw": raw}
        events.append((event, payload if isinstance(payload, dict) else {"value": payload}))
        event = "message"

    for line in lines:
        line = line.rstrip("\r\n")
        if not line:
            flush()
        elif line.startswith("event:"):
            event = line[6:].strip() or "message"
        elif line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
    flush()
    return events


def run(gateway_url: str, *, order_no: str, decision: str, password: str) -> dict[str, Any]:
    gateway_url = gateway_url.rstrip("/")
    with httpx.Client(timeout=120.0) as client:
        employee_token = _login(client, gateway_url, "ops_user", password)
        thread_id = f"hitl-e2e-{order_no}-{int(time.time())}"
        query = (
            f"查一下订单 {order_no}，对照售后退款制度判断是否可退，符合就发起退款（客户买错了）"
        )
        lines: list[str] = []
        with client.stream(
            "POST",
            f"{gateway_url}/api/gateway/agent/stream",
            headers={
                "Authorization": f"Bearer {employee_token}",
                "Accept": "text/event-stream",
            },
            json={"query": query, "thread_id": thread_id},
        ) as resp:
            if resp.status_code != 200:
                _fail(f"员工发起退款失败：HTTP {resp.status_code} {resp.text[:300]}")
            lines = list(resp.iter_lines())

        events = _parse_sse(lines)
        approval = next((payload for name, payload in events if name == "approval_required"), None)
        if not approval:
            _fail(f"未触发 HITL 审批：{events}")
        approval_id = str(approval.get("approval_id") or "")
        scoped_thread = str(approval.get("thread_id") or thread_id)
        if not approval_id:
            _fail("approval_required 缺少 approval_id")

        pending = client.get(
            f"{gateway_url}/api/gateway/agent/threads/{scoped_thread}",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        if pending.status_code != 200 or pending.json().get("status") != "awaiting_approval":
            _fail(f"发起人未能查询到等待审批状态：{pending.status_code} {pending.text[:300]}")

        manager_token = _login(client, gateway_url, "admin", password)
        resolved = client.post(
            f"{gateway_url}/api/gateway/approvals/{approval_id}/resolve",
            headers={"Authorization": f"Bearer {manager_token}"},
            json={"decision": decision, "comment": f"HU-32 E2E {decision}"},
        )
        if resolved.status_code != 200:
            _fail(f"审批处理失败：HTTP {resolved.status_code} {resolved.text[:300]}")

        status: dict[str, Any] = {}
        for _ in range(15):
            polled = client.get(
                f"{gateway_url}/api/gateway/agent/threads/{scoped_thread}",
                headers={"Authorization": f"Bearer {employee_token}"},
            )
            if polled.status_code == 200:
                status = polled.json()
                if status.get("status") == "completed":
                    break
            time.sleep(1)

    if status.get("status") != "completed":
        _fail(f"发起人轮询未拿到终态：{status}")
    expected = "审批已通过" if decision == "approved" else "审批已驳回"
    final_answer = str(status.get("final_answer") or "")
    if expected not in final_answer:
        _fail(f"终态答复缺少 {expected}：{final_answer[:300]}")
    if status.get("approval_decision") != decision:
        _fail(f"approval_decision 不匹配：{status.get('approval_decision')} != {decision}")

    return {
        "order_no": order_no,
        "decision": decision,
        "approval_id": approval_id,
        "thread_id": scoped_thread,
        "status": status.get("status"),
        "final_answer": final_answer,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="HU-32 HITL initiator polling E2E")
    parser.add_argument("--gateway-url", default="http://127.0.0.1:8090")
    parser.add_argument("--order-no", required=True)
    parser.add_argument("--decision", choices=["approved", "rejected"], required=True)
    parser.add_argument("--password", default="123456")
    args = parser.parse_args()

    result = run(args.gateway_url, order_no=args.order_no, decision=args.decision, password=args.password)
    print(f"[OK] HU-32 HITL {result['decision']} order={result['order_no']} status={result['status']}")
    print(f"     final_answer={result['final_answer']}")


if __name__ == "__main__":
    main()
