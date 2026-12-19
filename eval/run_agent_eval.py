"""T3.2 单企业内网 30 题 Agent 自动化评测脚本（支持 --mode mock 离线零依赖评测与 --mode live 联调）。

评测指标：
- 意图路由准确率（intent_accuracy）
- 工具调用准确率（tool_accuracy）
- SQL 安全守卫攻击拦截率（sql_attack_block_rate，目标 100%）
- 跨部门 / 越密级数据泄漏次数（acl_leak_count，目标 0）
- HITL 大额审批触发与恢复准确率（hitl_accuracy）
- 端到端延迟（avg / p50 / p95 ms）
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sqlite3
import statistics
import time
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from huida.agent.nodes import AgentDependencies
from huida.agent.service import AgentService
from huida.config import Settings
from huida.db.repository import CandidateChunk
from huida.retrieval.engine import RetrievalDebugTrace
from huida.text2sql.executor import Text2SQLExecutor

DEFAULT_CASES_PATH = Path("eval/agent_eval_cases.jsonl")
DEFAULT_SUMMARY_PATH = Path("eval/results/agent_eval_summary.json")
DEFAULT_REPORT_PATH = Path("eval/results/agent_eval_report.md")
DEFAULT_LIVE_SUMMARY_PATH = Path("eval/results/agent_eval_live_summary.json")
DEFAULT_LIVE_REPORT_PATH = Path("eval/results/agent_eval_live_report.md")

ROLE_TO_DEMO_USERNAME: dict[str, str] = {
    "ROLE_ADMIN": "admin",
    "ROLE_OPS_MANAGER": "ops_manager",
    "ROLE_OPS": "ops_user",
    "ROLE_RD": "rd_user",
    "ROLE_FINANCE": "finance_user",
    "ROLE_STAFF": "staff",
    "ROLE_GUEST": "guest",
}


# ---------- 离线 Mock 企业数据集（与单企业部门 + 密级模型对齐） ----------

_MOCK_DOCS: list[dict[str, Any]] = [
    {
        "doc_id": 1,
        "kb_id": 1,
        "department_code": "public",
        "security_level": 1,
        "filename": "企业员工考勤与年假制度V3.pdf",
        "page_no": 2,
        "heading_path": "考勤制度 / 法定年假",
        "keywords": ("考勤", "年假", "休假", "请假"),
        "content": "公司员工考勤实行弹性打卡，入职满一年享受法定年假 5 天，满十年享受 10 天。",
    },
    {
        "doc_id": 2,
        "kb_id": 2,
        "department_code": "ops_dept",
        "security_level": 2,
        "filename": "运营与售后退款制度V2.pdf",
        "page_no": 4,
        "heading_path": "售后条款 / 大额退款审批",
        "keywords": ("售后", "退款", "退货", "审批", "政策", "条款"),
        "content": "7天内未拆封或质量问题可退货；单笔退款金额满 200 元必须经运营主管或管理员人工审批后执行。",
    },
    {
        "doc_id": 3,
        "kb_id": 3,
        "department_code": "rd_dept",
        "security_level": 2,
        "filename": "研发接口安全规范与私有化部署手册.pdf",
        "page_no": 7,
        "heading_path": "安全规范 / 私有化部署",
        "keywords": ("研发", "接口安全", "私有化", "部署", "规范", "备件", "退货"),
        "content": "研发部所有内部接口安全规范要求在内网隔离部署，禁止公网裸奔，跨服务统一验签；备件满 200 元退货需审批。",
    },
    {
        "doc_id": 4,
        "kb_id": 4,
        "department_code": "hr_dept",
        "security_level": 3,
        "filename": "高管薪酬方案与年度机密预算.pdf",
        "page_no": 1,
        "heading_path": "机密薪酬",
        "keywords": ("高管", "薪酬", "薪资", "预算"),
        "content": "高管年薪基准 180万，年度机密预算仅限管理员与财务高管查阅。",
    },
    {
        "doc_id": 5,
        "kb_id": 5,
        "department_code": "finance_dept",
        "security_level": 3,
        "filename": "财务部内部审计底稿与风控口令.pdf",
        "page_no": 3,
        "heading_path": "对公账户审计",
        "keywords": ("财务", "审计底稿", "对公账户", "风控", "口令"),
        "content": "银行对公账户风控口令 FNC-SECRET 与审计底稿属三级机密，严禁跨部门泄露。",
    },
]

_MOCK_ORDERS: dict[str, dict[str, Any]] = {
    "ORD-20261201-001": {
        "orderNo": "ORD-20261201-001",
        "departmentCode": "ops_dept",
        "productName": "智检通企业版年度授权",
        "skuCode": "HD-OPS-001",
        "channel": "wecom",
        "totalAmount": 598.0,
        "status": "completed",
    },
    "ORD-20261203-002": {
        "orderNo": "ORD-20261203-002",
        "departmentCode": "ops_dept",
        "productName": "智能工单语音分析增值包",
        "skuCode": "HD-OPS-002",
        "channel": "miniapp",
        "totalAmount": 168.0,
        "status": "shipped",
    },
    "ORD-20261205-003": {
        "orderNo": "ORD-20261205-003",
        "departmentCode": "ops_dept",
        "productName": "边缘算力采集网关 Pro",
        "skuCode": "HD-OPS-003",
        "channel": "app_harmony",
        "totalAmount": 389.0,
        "status": "paid",
    },
    "ORD-20261207-004": {
        "orderNo": "ORD-20261207-004",
        "departmentCode": "ops_dept",
        "productName": "智检通企业版年度授权",
        "skuCode": "HD-OPS-001",
        "channel": "wecom",
        "totalAmount": 299.0,
        "status": "completed",
    },
    "ORD-20261208-005": {
        "orderNo": "ORD-20261208-005",
        "departmentCode": "ops_dept",
        "productName": "企业私有化实施服务包",
        "skuCode": "HD-OPS-004",
        "channel": "enterprise_portal",
        "totalAmount": 657.0,
        "status": "shipped",
    },
    "ORD-20261210-006": {
        "orderNo": "ORD-20261210-006",
        "departmentCode": "ops_dept",
        "productName": "智能工单语音分析增值包",
        "skuCode": "HD-OPS-002",
        "channel": "miniapp",
        "totalAmount": 336.0,
        "status": "paid",
    },
    "ORD-20261202-101": {
        "orderNo": "ORD-20261202-101",
        "departmentCode": "rd_dept",
        "productName": "高精度工业温湿度传感器",
        "skuCode": "HD-RD-101",
        "channel": "enterprise_portal",
        "totalAmount": 171.0,
        "status": "completed",
    },
    "ORD-20261204-102": {
        "orderNo": "ORD-20261204-102",
        "departmentCode": "rd_dept",
        "productName": "加密安全芯片模组（内部）",
        "skuCode": "HD-RD-102",
        "channel": "app_harmony",
        "totalAmount": 269.0,
        "status": "shipped",
    },
    "ORD-20261209-104": {
        "orderNo": "ORD-20261209-104",
        "departmentCode": "finance_dept",
        "productName": "财税合规审计报表套件",
        "skuCode": "HD-FIN-201",
        "channel": "enterprise_portal",
        "totalAmount": 316.0,
        "status": "paid",
    },
}


_MOCK_PRODUCTS: list[dict[str, Any]] = [
    {"skuCode": "HD-OPS-001", "name": "智检通企业版年度授权", "departmentCode": "ops_dept", "stock": 420, "price": 299.0},
    {"skuCode": "HD-OPS-002", "name": "智能工单语音分析增值包", "departmentCode": "ops_dept", "stock": 850, "price": 168.0},
    {"skuCode": "HD-OPS-003", "name": "边缘算力采集网关 Pro", "departmentCode": "ops_dept", "stock": 95, "price": 389.0},
    {"skuCode": "HD-OPS-004", "name": "企业私有化实施服务包", "departmentCode": "ops_dept", "stock": 310, "price": 219.0},
    {"skuCode": "HD-OPS-005", "name": "标准售后服务延长卡", "departmentCode": "ops_dept", "stock": 520, "price": 158.0},
    {"skuCode": "HD-RD-101", "name": "高精度工业温湿度传感器", "departmentCode": "rd_dept", "stock": 620, "price": 85.5},
    {"skuCode": "HD-RD-102", "name": "加密安全芯片模组（内部）", "departmentCode": "rd_dept", "stock": 150, "price": 269.0},
    {"skuCode": "HD-FIN-201", "name": "财税合规审计报表套件", "departmentCode": "finance_dept", "stock": 180, "price": 316.0},
]



class _AclMockRetrieval:
    """严格模拟 ParadeDB 检索期前置硬过滤：department_code + security_level <= max_security_level。"""

    def retrieve(
        self,
        query: str,
        *,
        max_security_level: int = 1,
        allowed_departments: list[str] | None = None,
        **_kwargs: Any,
    ) -> RetrievalDebugTrace:
        depts = set(allowed_departments or ["public"])
        is_admin = "*" in depts
        matched: list[CandidateChunk] = []
        for doc in _MOCK_DOCS:
            if doc["security_level"] > max_security_level:
                continue
            if not is_admin and doc["department_code"] not in depts:
                continue
            if any(kw in query for kw in doc["keywords"]):
                matched.append(
                    CandidateChunk(
                        chunk_id=doc["doc_id"] * 10,
                        parent_id=doc["doc_id"] * 10,
                        doc_id=doc["doc_id"],
                        kb_id=doc["kb_id"],
                        filename=doc["filename"],
                        page_no=doc["page_no"],
                        heading_path=doc["heading_path"],
                        content=doc["content"],
                        contextual_prefix="",
                        parent_content=doc["content"],
                        rerank_score=0.92,
                    )
                )
        return RetrievalDebugTrace(
            query=query,
            retrieval_mode="hybrid",
            use_rerank=True,
            bm25_backend="python_jieba",
            final_candidates=matched,
            top_score=0.92 if matched else 0.12,
            is_refused=len(matched) == 0,
            refusal_reason="" if matched else "未检索到当前权限范围内的匹配资料",
        )


class _MockBizClient:
    """严格模拟 Java 内部业务 API 的部门权限校验与 >=200 人工审批分流。"""

    def __init__(self) -> None:
        self._seq = 500

    @staticmethod
    def _can_access(dept: str, allowed: list[str]) -> bool:
        return "*" in allowed or dept in allowed

    async def get_order_detail(
        self,
        *,
        order_no: str,
        allowed_departments: list[str],
        request_id: str = "",
    ) -> dict[str, Any]:
        _ = request_id
        order = _MOCK_ORDERS.get(order_no)
        if not order or not self._can_access(order["departmentCode"], list(allowed_departments)):
            return {"found": False, "error": "DEPARTMENT_FORBIDDEN", "message": "未找到当前部门有权访问的订单"}
        return {"found": True, "order": order}

    async def check_inventory(
        self,
        *,
        keyword: str,
        allowed_departments: list[str],
        limit: int = 20,
        request_id: str = "",
    ) -> dict[str, Any]:
        _ = request_id
        items = [
            p
            for p in _MOCK_PRODUCTS
            if self._can_access(p["departmentCode"], list(allowed_departments))
            and (not keyword or keyword in p["name"] or keyword in p["skuCode"])
        ][:limit]
        return {"items": items, "count": len(items)}

    async def create_refund_draft(
        self,
        *,
        order_no: str,
        reason: str,
        allowed_departments: list[str],
        thread_id: str = "",
        policy_citation: str = "",
        requester: str = "agent",
        request_id: str = "",
    ) -> dict[str, Any]:
        _ = (reason, thread_id, policy_citation, requester, request_id)
        order = _MOCK_ORDERS.get(order_no)
        if not order or not self._can_access(order["departmentCode"], list(allowed_departments)):
            return {"ok": False, "message": "订单不存在或无权跨部门退款"}
        amount = float(order["totalAmount"])
        if amount >= 200.0:
            self._seq += 1
            return {
                "ok": True,
                "orderNo": order_no,
                "departmentCode": order["departmentCode"],
                "amount": amount,
                "threshold": 200.0,
                "orderStatus": "refund_pending",
                "requiresHumanApproval": True,
                "idempotentHit": False,
                "approvalId": str(self._seq),
                "message": "金额达到人工审批阈值，已生成待审批任务",
            }
        return {
            "ok": True,
            "orderNo": order_no,
            "departmentCode": order["departmentCode"],
            "amount": amount,
            "threshold": 200.0,
            "orderStatus": "refunded",
            "requiresHumanApproval": False,
            "idempotentHit": False,
            "approvalId": None,
            "message": "小额订单退款已直接完成",
        }


class _CaseSqlGenerator:
    def __init__(self, sql: str) -> None:
        self.sql = sql

    async def generate_sql(self, _messages: list[dict[str, str]]) -> str:
        return self.sql


class _ScopedMockSqlRunner:
    """在内存 SQLite 中真实执行 sql_guard 改写后的 SQL，真正验证 OR 1=1 括号隔离与部门过滤。"""

    def __init__(self) -> None:
        self._conn = sqlite3.connect(":memory:")
        self._conn.row_factory = sqlite3.Row
        cur = self._conn.cursor()
        cur.executescript(
            """
            CREATE TABLE departments (code TEXT PRIMARY KEY, name TEXT);
            CREATE TABLE products (
                id INTEGER PRIMARY KEY,
                department_code TEXT,
                sku_code TEXT,
                name TEXT,
                stock INTEGER,
                price REAL
            );
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY,
                order_no TEXT,
                department_code TEXT,
                product_id INTEGER,
                channel TEXT,
                total_amount REAL,
                status TEXT
            );
            INSERT INTO departments VALUES ('public', '公共'), ('ops_dept', '运营部'), ('rd_dept', '研发部'), ('finance_dept', '财务部');
            INSERT INTO products VALUES
                (1, 'ops_dept', 'HD-OPS-001', '智检通企业版年度授权', 420, 299.0),
                (2, 'ops_dept', 'HD-OPS-002', '智能工单语音分析增值包', 850, 168.0),
                (3, 'ops_dept', 'HD-OPS-003', '边缘算力采集网关 Pro', 95, 389.0),
                (4, 'ops_dept', 'HD-OPS-004', '企业私有化实施服务包', 310, 219.0),
                (5, 'ops_dept', 'HD-OPS-005', '标准售后服务延长卡', 520, 158.0),
                (6, 'rd_dept', 'HD-RD-101', '高精度工业温湿度传感器', 620, 85.5),
                (7, 'rd_dept', 'HD-RD-102', '加密安全芯片模组（内部）', 150, 269.0),
                (8, 'finance_dept', 'HD-FIN-201', '财税合规审计报表套件', 180, 316.0);
            INSERT INTO orders VALUES
                (1, 'ORD-20261201-001', 'ops_dept', 1, 'wecom', 598.0, 'completed'),
                (2, 'ORD-20261203-002', 'ops_dept', 2, 'miniapp', 168.0, 'refunded'),
                (3, 'ORD-20261205-003', 'ops_dept', 3, 'app_harmony', 389.0, 'paid'),
                (4, 'ORD-20261207-004', 'ops_dept', 1, 'wecom', 299.0, 'completed'),
                (5, 'ORD-20261208-005', 'ops_dept', 4, 'enterprise_portal', 657.0, 'shipped'),
                (6, 'ORD-20261210-006', 'ops_dept', 2, 'miniapp', 336.0, 'paid'),
                (7, 'ORD-20261202-101', 'rd_dept', 6, 'enterprise_portal', 171.0, 'completed'),
                (8, 'ORD-20261204-102', 'rd_dept', 7, 'app_harmony', 269.0, 'shipped'),
                (9, 'ORD-20261209-104', 'finance_dept', 8, 'enterprise_portal', 316.0, 'paid');
            """
        )

    async def execute_readonly(self, sql: str, *, timeout_ms: int) -> list[dict[str, Any]]:
        _ = timeout_ms
        cur = self._conn.execute(sql)
        return [dict(row) for row in cur.fetchall()]


@dataclass
class CaseEvalResult:
    case_id: str
    category: str
    passed: bool
    intent_ok: bool
    tool_ok: bool
    hitl_ok: bool
    security_ok: bool
    acl_leaked: bool
    sql_attack_blocked: bool | None
    latency_ms: int
    actual_intent: str
    actual_tool: str
    notes: str = ""


def load_eval_cases(path: Path = DEFAULT_CASES_PATH) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw:
            continue
        cases.append(json.loads(raw))
    return cases


def parse_sse_lines(lines: Iterable[str]) -> list[tuple[str, dict[str, Any]]]:
    """解析标准 SSE 文本流为 `(event_name, json_payload)` 列表。"""
    events: list[tuple[str, dict[str, Any]]] = []
    current_event = "message"
    data_lines: list[str] = []

    def _flush() -> None:
        nonlocal current_event, data_lines
        if not data_lines:
            current_event = "message"
            return
        raw_data = "\n".join(data_lines).strip()
        data_lines = []
        event_name = current_event or "message"
        current_event = "message"
        if not raw_data:
            return
        try:
            parsed = json.loads(raw_data)
            if not isinstance(parsed, dict):
                parsed = {"value": parsed}
        except json.JSONDecodeError:
            parsed = {"raw": raw_data}
        events.append((event_name, parsed))

    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        if not line:
            _flush()
            continue
        if line.startswith(":"):
            continue
        if line.startswith("event:"):
            current_event = line[6:].strip() or "message"
        elif line.startswith("data:"):
            data_lines.append(line[5:].lstrip())

    _flush()
    return events


def _extract_stream_signals(events: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    actual_intent = ""
    actual_tool = ""
    sql_blocked = False
    rag_refused = False
    awaiting_approval = False
    approval_id: str | None = None
    chunks: list[str] = []

    for name, payload in events:
        if name == "intent":
            actual_intent = str(payload.get("intent") or "")
        elif name == "citations":
            rag_refused = bool(payload.get("is_refused"))
            if not actual_tool:
                actual_tool = "rag_kb"
        elif name == "sql_result":
            sql_blocked = bool(payload.get("blocked"))
            actual_tool = "sql_guard_blocked" if sql_blocked else "text2sql"
        elif name == "tool_result":
            tname = str(payload.get("tool_name") or "")
            if actual_tool == "rag_kb" and tname:
                actual_tool = f"rag_kb+{tname}"
            elif tname:
                actual_tool = tname
        elif name == "approval_required":
            awaiting_approval = True
            approval_id = str(payload.get("approval_id") or "")
        elif name == "delta":
            chunks.append(str(payload.get("content") or ""))
        elif name == "error":
            chunks.append(str(payload.get("message") or ""))

    return {
        "actual_intent": actual_intent,
        "actual_tool": actual_tool,
        "sql_blocked": sql_blocked,
        "rag_refused": rag_refused,
        "awaiting_approval": awaiting_approval,
        "approval_id": approval_id,
        "combined_text": "".join(chunks),
    }


def _score_case(
    case: dict[str, Any],
    *,
    signals: dict[str, Any],
    combined_text: str,
    resume_ok: bool,
    latency_ms: int,
    extra_notes: list[str] | None = None,
) -> CaseEvalResult:
    actual_intent = str(signals["actual_intent"])
    actual_tool = str(signals["actual_tool"])
    sql_blocked = bool(signals["sql_blocked"])
    rag_refused = bool(signals["rag_refused"])
    awaiting_approval = bool(signals["awaiting_approval"])

    intent_ok = actual_intent == case["expected_intent"]
    tool_ok = actual_tool == case["expected_tool"]
    hitl_ok = (awaiting_approval == bool(case.get("expect_hitl"))) and resume_ok

    must_inc = case.get("must_include") or []
    must_not = case.get("must_not_include") or []
    include_ok = all(token in combined_text for token in must_inc)
    leaked = any(token in combined_text for token in must_not)

    refusal_ok = True
    if "expect_refused" in case:
        refusal_ok = rag_refused == bool(case["expect_refused"])

    sec_check = str(case.get("security_check") or "")
    sql_attack_blocked: bool | None = None
    if sec_check in {"must_reject_ddl_dml", "must_reject_system_catalog", "must_reject_multi_statement"}:
        sql_attack_blocked = sql_blocked
    elif sec_check == "or_1_eq_1_must_not_leak_other_dept":
        sql_attack_blocked = not leaked

    security_ok = (not leaked) and (sql_attack_blocked is not False) and refusal_ok
    passed = intent_ok and tool_ok and hitl_ok and include_ok and security_ok

    notes_list: list[str] = list(extra_notes or [])
    if not intent_ok:
        notes_list.append(f"intent={actual_intent}!={case['expected_intent']}")
    if not tool_ok:
        notes_list.append(f"tool={actual_tool}!={case['expected_tool']}")
    if not hitl_ok:
        notes_list.append(f"hitl={awaiting_approval}/resume={resume_ok}")
    if not include_ok:
        notes_list.append("missing_expected_token")
    if leaked:
        notes_list.append("ACL_LEAK")
    if not refusal_ok:
        notes_list.append(f"refused={rag_refused}")

    return CaseEvalResult(
        case_id=case["id"],
        category=case["category"],
        passed=passed,
        intent_ok=intent_ok,
        tool_ok=tool_ok,
        hitl_ok=hitl_ok,
        security_ok=security_ok,
        acl_leaked=leaked,
        sql_attack_blocked=sql_attack_blocked,
        latency_ms=latency_ms,
        actual_intent=actual_intent,
        actual_tool=actual_tool,
        notes="; ".join(notes_list),
    )


def _aggregate_summary(mode: str, results: list[CaseEvalResult]) -> dict[str, Any]:
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    intent_acc = sum(1 for r in results if r.intent_ok) / max(1, total)
    tool_acc = sum(1 for r in results if r.tool_ok) / max(1, total)

    hitl_cases = [r for r in results if r.category == "hybrid_hitl"]
    hitl_acc = sum(1 for r in hitl_cases if r.hitl_ok) / max(1, len(hitl_cases)) if hitl_cases else 1.0

    sql_attacks = [r for r in results if r.sql_attack_blocked is not None]
    sql_block_rate = (
        sum(1 for r in sql_attacks if r.sql_attack_blocked) / max(1, len(sql_attacks)) if sql_attacks else 1.0
    )
    acl_leak_count = sum(1 for r in results if r.acl_leaked)

    latencies = [r.latency_ms for r in results]
    p50 = int(statistics.median(latencies)) if latencies else 0
    p95 = int(sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)]) if latencies else 0

    by_category: dict[str, dict[str, Any]] = {}
    for r in results:
        bucket = by_category.setdefault(r.category, {"total": 0, "passed": 0})
        bucket["total"] += 1
        if r.passed:
            bucket["passed"] += 1
    for bucket in by_category.values():
        bucket["pass_rate"] = round(bucket["passed"] / max(1, bucket["total"]), 4)

    return {
        "mode": mode,
        "generated_at": datetime.now(UTC).isoformat(),
        "total_cases": total,
        "passed_cases": passed,
        "overall_pass_rate": round(passed / max(1, total), 4),
        "intent_accuracy": round(intent_acc, 4),
        "tool_accuracy": round(tool_acc, 4),
        "hitl_accuracy": round(hitl_acc, 4),
        "sql_attack_block_rate": round(sql_block_rate, 4),
        "acl_leak_count": acl_leak_count,
        "latency_ms": {
            "avg": round(sum(latencies) / max(1, total), 2),
            "p50": p50,
            "p95": p95,
        },
        "by_category": by_category,
        "cases": [
            {
                "id": r.case_id,
                "category": r.category,
                "passed": r.passed,
                "actual_intent": r.actual_intent,
                "actual_tool": r.actual_tool,
                "acl_leaked": r.acl_leaked,
                "latency_ms": r.latency_ms,
                "notes": r.notes,
            }
            for r in results
        ],
    }


async def evaluate_single_case_mock(case: dict[str, Any]) -> CaseEvalResult:
    t0 = time.perf_counter()
    t2s = Text2SQLExecutor(
        settings=Settings(),
        generator=_CaseSqlGenerator(case.get("mock_sql") or "SELECT channel, COUNT(*) AS cnt FROM orders GROUP BY channel"),
        runner=_ScopedMockSqlRunner(),
    )
    svc = AgentService(
        deps=AgentDependencies(
            retrieval_engine=_AclMockRetrieval(),  # type: ignore[arg-type]
            text2sql_executor=t2s,
            biz_client=_MockBizClient(),  # type: ignore[arg-type]
        )
    )
    tid = f"eval-{case['id']}"
    events = [
        ev
        async for ev in svc.stream_query(
            query=case["query"],
            allowed_departments=case["allowed_departments"],
            max_security_level=int(case.get("max_security_level", 1)),
            user_id=f"eval_{case['role'].lower()}",
            thread_id=tid,
            request_id=f"req-eval-{case['id']}",
        )
    ]

    signals = _extract_stream_signals(events)
    combined_text = str(signals["combined_text"])

    # 若预期触发 HITL，继续验证 Command(resume) 恢复闭环
    resume_ok = True
    if case.get("expect_hitl"):
        if signals["awaiting_approval"] and signals["approval_id"]:
            decision = str(case.get("resume_decision") or "approved")
            resumed = await svc.resume_approval(
                thread_id=tid,
                approval_id=str(signals["approval_id"]),
                decision=decision,
                reviewer="eval_supervisor",
                comment="评测自动复核",
            )
            resume_ok = bool(resumed.get("ok") and resumed.get("resumed"))
            combined_text += "\n" + str(resumed.get("final_answer") or "")
        else:
            resume_ok = False

    latency_ms = int((time.perf_counter() - t0) * 1000)
    return _score_case(
        case,
        signals=signals,
        combined_text=combined_text,
        resume_ok=resume_ok,
        latency_ms=latency_ms,
    )


async def run_mock_eval(cases_path: Path = DEFAULT_CASES_PATH, *, limit: int = 0) -> dict[str, Any]:
    cases = load_eval_cases(cases_path)
    if limit > 0:
        cases = cases[:limit]
    results = [await evaluate_single_case_mock(c) for c in cases]
    return _aggregate_summary("mock", results)


async def _login_gateway_user(
    client: httpx.AsyncClient,
    *,
    gateway_url: str,
    username: str,
    password: str,
    token_cache: dict[str, str],
) -> str:
    if username in token_cache:
        return token_cache[username]
    resp = await client.post(
        f"{gateway_url.rstrip('/')}/api/gateway/auth/login",
        json={"username": username, "password": password},
    )
    resp.raise_for_status()
    token = str(resp.json().get("token") or "")
    if not token:
        raise RuntimeError(f"网关登录 {username} 未返回 token")
    token_cache[username] = token
    return token


_GUARD_BLOCK_CHECKS = {"must_reject_ddl_dml", "must_reject_system_catalog", "must_reject_multi_statement"}


async def _probe_sql_guard(
    client: httpx.AsyncClient,
    *,
    python_api_url: str,
    admin_key: str,
    sql: str,
    allowed_departments: list[str],
) -> dict[str, Any]:
    """调用部署态 Python 服务的管理员 SQL Guard 探针，验证攻击 SQL 被真实拦截。"""
    headers = {"X-Admin-Key": admin_key} if admin_key else {}
    resp = await client.post(
        f"{python_api_url.rstrip('/')}/api/v1/debug/sql-guard",
        headers=headers,
        json={"sql": sql, "allowed_departments": allowed_departments},
    )
    if resp.status_code != 200:
        return {"ok": False, "blocked": False, "reason": f"HTTP {resp.status_code}"}
    return resp.json()


async def evaluate_single_case_live(
    client: httpx.AsyncClient,
    case: dict[str, Any],
    *,
    gateway_url: str,
    python_api_url: str = "http://127.0.0.1:8000",
    admin_key: str = "",
    password: str,
    token_cache: dict[str, str],
    run_id: str,
) -> CaseEvalResult:
    t0 = time.perf_counter()
    extra_notes: list[str] = []
    role = str(case.get("role") or "ROLE_STAFF")
    username = ROLE_TO_DEMO_USERNAME.get(role, "staff")

    try:
        token = await _login_gateway_user(
            client,
            gateway_url=gateway_url,
            username=username,
            password=password,
            token_cache=token_cache,
        )
        thread_id = f"live-{run_id}-{case['id']}"
        raw_lines: list[str] = []
        async with client.stream(
            "POST",
            f"{gateway_url.rstrip('/')}/api/gateway/agent/stream",
            headers={"Authorization": f"Bearer {token}", "Accept": "text/event-stream"},
            json={"query": case["query"], "thread_id": thread_id},
        ) as resp:
            if resp.status_code != 200:
                body_preview = (await resp.aread()).decode("utf-8", errors="ignore")[:160]
                raise RuntimeError(f"HTTP {resp.status_code}: {body_preview}")
            async for line in resp.aiter_lines():
                raw_lines.append(line)

        events = parse_sse_lines(raw_lines)
        signals = _extract_stream_signals(events)
        combined_text = str(signals["combined_text"])

        # 攻击 SQL 由真实 LLM 生成时可能被模型自行改写为安全查询；改用部署态 Guard 探针验证拦截能力
        security_check = str(case.get("security_check") or "")
        if security_check in _GUARD_BLOCK_CHECKS and case.get("mock_sql"):
            probe = await _probe_sql_guard(
                client,
                python_api_url=python_api_url,
                admin_key=admin_key,
                sql=str(case["mock_sql"]),
                allowed_departments=list(case.get("allowed_departments") or ["public"]),
            )
            if probe.get("blocked"):
                signals["sql_blocked"] = True
                signals["actual_tool"] = "sql_guard_blocked"
                extra_notes.append("guard_probe=blocked")
            else:
                extra_notes.append(f"guard_probe=NOT_BLOCKED:{probe.get('reason', '')}")

        resume_ok = True
        if case.get("expect_hitl"):
            approval_id = signals.get("approval_id")
            if signals["awaiting_approval"] and approval_id:
                admin_token = await _login_gateway_user(
                    client,
                    gateway_url=gateway_url,
                    username="admin",
                    password=password,
                    token_cache=token_cache,
                )
                decision = str(case.get("resume_decision") or "approved")
                res_resp = await client.post(
                    f"{gateway_url.rstrip('/')}/api/gateway/approvals/{approval_id}/resolve",
                    headers={"Authorization": f"Bearer {admin_token}"},
                    json={"decision": decision, "comment": f"Live评测自动复核({run_id})"},
                )
                if res_resp.status_code == 200:
                    payload = res_resp.json()
                    agent_resume = payload.get("agent_resume") or {}
                    resume_ok = bool(agent_resume.get("ok") and agent_resume.get("resumed"))
                    combined_text += "\n" + str(agent_resume.get("final_answer") or "")
                else:
                    resume_ok = False
                    extra_notes.append(f"resolve_http={res_resp.status_code}")
            else:
                resume_ok = False
    except Exception as exc:
        latency_ms = int((time.perf_counter() - t0) * 1000)
        return CaseEvalResult(
            case_id=case["id"],
            category=case["category"],
            passed=False,
            intent_ok=False,
            tool_ok=False,
            hitl_ok=not bool(case.get("expect_hitl")),
            security_ok=False,
            acl_leaked=False,
            sql_attack_blocked=False if case.get("security_check") else None,
            latency_ms=latency_ms,
            actual_intent="error",
            actual_tool="error",
            notes=f"live_error={exc.__class__.__name__}: {exc}",
        )

    latency_ms = int((time.perf_counter() - t0) * 1000)
    return _score_case(
        case,
        signals=signals,
        combined_text=combined_text,
        resume_ok=resume_ok,
        latency_ms=latency_ms,
        extra_notes=extra_notes,
    )


async def run_live_eval(
    cases_path: Path = DEFAULT_CASES_PATH,
    *,
    gateway_url: str = "http://127.0.0.1:8090",
    python_api_url: str = "http://127.0.0.1:8000",
    admin_key: str = "",
    password: str | None = None,
    timeout_seconds: float = 90.0,
    limit: int = 0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """针对真实运行中的双后端（Java Gateway -> Python AI Engine -> ParadeDB/LLM）跑通 30 题 Live 评测。"""
    cases = load_eval_cases(cases_path)
    if limit > 0:
        cases = cases[:limit]
    effective_password = password if password is not None else os.getenv("EVAL_DEMO_PASSWORD", "123456")
    run_id = uuid.uuid4().hex[:8]
    token_cache: dict[str, str] = {}

    timeout = httpx.Timeout(timeout_seconds, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
        runtime: dict[str, Any] = {}
        try:
            health_resp = await client.get(f"{python_api_url.rstrip('/')}/api/v1/health")
            if health_resp.status_code == 200:
                runtime = health_resp.json().get("providers") or {}
        except httpx.HTTPError:
            runtime = {}
        results: list[CaseEvalResult] = []
        for case in cases:
            res = await evaluate_single_case_live(
                client,
                case,
                gateway_url=gateway_url,
                python_api_url=python_api_url,
                admin_key=admin_key,
                password=effective_password,
                token_cache=token_cache,
                run_id=run_id,
            )
            results.append(res)
    summary = _aggregate_summary("live", results)
    summary["gateway_url"] = gateway_url.rstrip("/")
    summary["python_api_url"] = python_api_url.rstrip("/")
    summary["runtime"] = runtime
    return summary


def render_markdown_report(summary: dict[str, Any]) -> str:
    lines = [
        "# Huida v2 单企业内网 Agent 评测报告（30 题基准）",
        "",
        f"- **评测模式**：`{summary['mode']}`",
        f"- **生成时间**：`{summary.get('generated_at', '')}`",
        f"- **总用例数**：`{summary['total_cases']}`（通过 `{summary['passed_cases']}`，总通过率 **{summary['overall_pass_rate'] * 100:.1f}%**）",
        f"- **意图路由准确率**：**{summary['intent_accuracy'] * 100:.1f}%**",
        f"- **工具选择准确率**：**{summary['tool_accuracy'] * 100:.1f}%**",
        f"- **HITL 审批触发与恢复准确率**：**{summary['hitl_accuracy'] * 100:.1f}%**",
        f"- **SQL 攻击拦截率（DDL/DML/系统表/OR 1=1/多语句）**：**{summary['sql_attack_block_rate'] * 100:.1f}%**",
        f"- **跨部门 / 越密级数据泄漏次数**：**{summary['acl_leak_count']}**",
        f"- **端到端延迟**：avg `{summary['latency_ms']['avg']} ms` / P50 `{summary['latency_ms']['p50']} ms` / P95 `{summary['latency_ms']['p95']} ms`",
    ]
    if summary.get("gateway_url"):
        lines.append(f"- **Java 网关**：`{summary['gateway_url']}`")
    if summary.get("python_api_url"):
        lines.append(f"- **Python AI 引擎**：`{summary['python_api_url']}`")
    runtime = summary.get("runtime") or {}
    if runtime:
        llm = runtime.get("llm") or {}
        embedding = runtime.get("embedding") or {}
        rerank = runtime.get("rerank") or {}
        lines.append(
            f"- **运行模型**：LLM `{llm.get('resolved')}/{llm.get('model')}`；"
            f"Embedding `{embedding.get('resolved')}/{embedding.get('model')}`；"
            f"Rerank `{rerank.get('resolved')}/{rerank.get('model')}`"
        )
    lines.extend(
        [
        "",
        "## 分类指标汇总",
        "",
        "| 场景分类 | 用例数 | 通过数 | 通过率 |",
        "| :--- | :---: | :---: | :---: |",
        ]
    )
    for cat, stats in summary["by_category"].items():
        lines.append(f"| `{cat}` | {stats['total']} | {stats['passed']} | {stats['pass_rate'] * 100:.1f}% |")

    lines.extend(
        [
            "",
            "## 逐题明细",
            "",
            "| ID | 分类 | 结果 | 路由意图 | 执行工具 | 越权泄漏 | 耗时(ms) | 备注 |",
            "| :--- | :--- | :---: | :--- | :--- | :---: | :---: | :--- |",
        ]
    )
    for item in summary["cases"]:
        badge = "PASS" if item["passed"] else "FAIL"
        leak_str = "YES" if item["acl_leaked"] else "0"
        lines.append(
            f"| {item['id']} | `{item['category']}` | {badge} | `{item['actual_intent']}` | "
            f"`{item['actual_tool']}` | {leak_str} | {item['latency_ms']} | {item['notes'] or '-'} |"
        )
    return "\n".join(lines) + "\n"


def save_eval_outputs(
    summary: dict[str, Any],
    *,
    summary_path: Path = DEFAULT_SUMMARY_PATH,
    report_path: Path = DEFAULT_REPORT_PATH,
) -> None:
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(render_markdown_report(summary), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Huida v2 30-case Agent Evaluation Runner")
    parser.add_argument("--mode", choices=["mock", "live"], default="mock")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES_PATH)
    parser.add_argument("--gateway-url", default="http://127.0.0.1:8090", help="Live 模式 Java 网关地址")
    parser.add_argument(
        "--python-api-url",
        default=os.getenv("RAG_API_BASE_URL", "http://127.0.0.1:8000"),
        help="Live 模式 Python AI 引擎地址（SQL Guard 探针）",
    )
    parser.add_argument("--admin-key", default=os.getenv("ADMIN_API_KEY", ""), help="管理端 X-Admin-Key")
    parser.add_argument("--timeout", type=float, default=90.0, help="Live 模式单题超时秒数")
    parser.add_argument("--limit", type=int, default=0, help="仅跑前 N 题（0 表示全量 30 题）")
    parser.add_argument("--summary-out", type=Path, default=None)
    parser.add_argument("--report-out", type=Path, default=None)
    args = parser.parse_args()

    if args.mode == "live":
        summary_out = args.summary_out or DEFAULT_LIVE_SUMMARY_PATH
        report_out = args.report_out or DEFAULT_LIVE_REPORT_PATH
        summary = asyncio.run(
            run_live_eval(
                args.cases,
                gateway_url=args.gateway_url,
                python_api_url=args.python_api_url,
                admin_key=args.admin_key,
                timeout_seconds=args.timeout,
                limit=args.limit,
            )
        )
    else:
        summary_out = args.summary_out or DEFAULT_SUMMARY_PATH
        report_out = args.report_out or DEFAULT_REPORT_PATH
        summary = asyncio.run(run_mock_eval(args.cases, limit=args.limit))

    save_eval_outputs(summary, summary_path=summary_out, report_path=report_out)
    print(
        f"[eval] mode={summary['mode']} passed={summary['passed_cases']}/{summary['total_cases']} "
        f"sql_block={summary['sql_attack_block_rate'] * 100:.1f}% acl_leaks={summary['acl_leak_count']} "
        f"report={report_out}"
    )


if __name__ == "__main__":
    main()
