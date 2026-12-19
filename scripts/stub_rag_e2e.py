#!/usr/bin/env python3
"""确定性 Stub RAG E2E：真实上传 → 解析 → 分块 → 向量化 → 入库 → 检索 → ACL 过滤。

前置：目标 Python AI 引擎以 EMBEDDING_PROVIDER=stub / RERANK_PROVIDER=stub 启动。
该脚本不依赖任何外部模型 Key，供 CI 与本地离线回归使用。
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent


def _demo_dir() -> Path:
    candidates = [
        Path(os.getenv("DEMO_POLICY_DIR", "")) if os.getenv("DEMO_POLICY_DIR") else None,
        Path("/app/data/demo_policies"),
        Path.cwd() / "data" / "demo_policies",
        ROOT / "data" / "demo_policies",
    ]
    for candidate in candidates:
        if candidate and candidate.is_dir():
            return candidate
    return ROOT / "data" / "demo_policies"


DEMO_DIR = _demo_dir()


@dataclass(frozen=True)
class DocSpec:
    kb_name: str
    department_code: str
    security_level: int
    filename: str
    query: str
    expected_tokens: tuple[str, ...]


DOC_SPECS = (
    DocSpec(
        kb_name="慧答公开制度库（Stub E2E）",
        department_code="public",
        security_level=1,
        filename="L1_public_attendance_policy.md",
        query="公司员工考勤与法定年假制度有什么规定？",
        expected_tokens=("年假", "考勤"),
    ),
    DocSpec(
        kb_name="运营售后制度库（Stub E2E）",
        department_code="ops_dept",
        security_level=2,
        filename="L2_ops_refund_policy.md",
        query="售后退款制度对大额退款审批有什么要求？",
        expected_tokens=("200", "审批"),
    ),
    DocSpec(
        kb_name="研发安全规范库（Stub E2E）",
        department_code="rd_dept",
        security_level=2,
        filename="L2_rd_security_policy.md",
        query="研发接口安全规范与私有化部署要求是什么？",
        expected_tokens=("安全规范", "内网"),
    ),
    DocSpec(
        kb_name="财务机密制度库（Stub E2E）",
        department_code="finance_dept",
        security_level=3,
        filename="L3_finance_confidential_policy.md",
        query="2026 年度高管薪酬方案与机密预算明细？",
        expected_tokens=("180", "FNC-SECRET"),
    ),
)


def _fail(message: str) -> None:
    print(f"[FAIL] {message}", file=sys.stderr)
    raise SystemExit(1)


def _headers(admin_key: str) -> dict[str, str]:
    return {"X-Admin-Key": admin_key} if admin_key else {}


def _wait_health(client: httpx.Client, base_url: str, timeout_seconds: float = 90.0) -> dict[str, Any]:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            resp = client.get(f"{base_url}/api/v1/health")
            if resp.status_code == 200:
                return resp.json()
        except httpx.HTTPError:
            pass
        time.sleep(2)
    _fail(f"AI 引擎健康检查超时：{base_url}/api/v1/health")


def _ensure_kb(client: httpx.Client, base_url: str, headers: dict[str, str], spec: DocSpec) -> int:
    listing = client.get(f"{base_url}/api/v1/kbs", headers=headers)
    listing.raise_for_status()
    for item in listing.json().get("items") or []:
        if item.get("name") == spec.kb_name:
            if item.get("department_code") != spec.department_code:
                _fail(f"知识库 {spec.kb_name} 已存在但部门不匹配：{item.get('department_code')}")
            return int(item["id"])

    created = client.post(
        f"{base_url}/api/v1/kbs",
        headers=headers,
        json={
            "name": spec.kb_name,
            "description": "Deterministic Stub RAG E2E fixture",
            "department_code": spec.department_code,
        },
    )
    created.raise_for_status()
    return int(created.json()["item"]["id"])


def _upload_doc(client: httpx.Client, base_url: str, headers: dict[str, str], spec: DocSpec, kb_id: int) -> dict[str, Any]:
    path = DEMO_DIR / spec.filename
    if not path.is_file():
        _fail(f"缺少演示文档：{path}")
    with path.open("rb") as handle:
        resp = client.post(
            f"{base_url}/api/v1/documents/upload",
            headers=headers,
            files={"file": (spec.filename, handle, "text/markdown")},
            data={
                "kb_id": str(kb_id),
                "parse_engine": "smart_auto",
                "chunk_strategy": "parent_child",
                "async_mode": "false",
                "dedup_strategy": "replace",
                "security_level": str(spec.security_level),
            },
        )
    if resp.status_code != 200:
        _fail(f"文档上传失败 {spec.filename}: HTTP {resp.status_code} {resp.text[:300]}")
    payload = resp.json()
    if payload.get("status") != "completed":
        _fail(f"文档未完成入库 {spec.filename}: {payload}")
    return payload


def _retrieve(
    client: httpx.Client,
    base_url: str,
    headers: dict[str, str],
    *,
    query: str,
    kb_ids: list[int],
    max_security_level: int,
) -> dict[str, Any]:
    resp = client.post(
        f"{base_url}/api/v1/debug/retrieve",
        headers=headers,
        json={
            "query": query,
            "kb_ids": kb_ids,
            "retrieval_mode": "hybrid",
            "use_rerank": True,
            "use_query_rewrite": False,
            "max_security_level": max_security_level,
            "top_n": 5,
        },
    )
    if resp.status_code != 200:
        _fail(f"检索失败 query={query}: HTTP {resp.status_code} {resp.text[:300]}")
    return resp.json()


def run(base_url: str, admin_key: str, *, require_stub: bool = True) -> dict[str, Any]:
    base_url = base_url.rstrip("/")
    headers = _headers(admin_key)
    summary: dict[str, Any] = {"health": {}, "documents": [], "retrieval": [], "acl": []}
    with httpx.Client(timeout=120.0) as client:
        health = _wait_health(client, base_url)
        summary["health"] = health.get("providers", {})
        embedding_model = ((health.get("providers") or {}).get("embedding") or {}).get("model")
        if require_stub and embedding_model != "stub-hash-embedding":
            _fail(f"E2E 需要 EMBEDDING_PROVIDER=stub，当前 model={embedding_model}")

        kb_ids: dict[str, int] = {}
        for spec in DOC_SPECS:
            kb_id = _ensure_kb(client, base_url, headers, spec)
            kb_ids[spec.filename] = kb_id
            result = _upload_doc(client, base_url, headers, spec, kb_id)
            summary["documents"].append(
                {
                    "filename": spec.filename,
                    "kb_id": kb_id,
                    "parent_count": result.get("parent_count"),
                    "child_count": result.get("child_count"),
                }
            )
            if int(result.get("child_count") or 0) <= 0:
                _fail(f"文档未产生子块：{spec.filename}")

        for spec in DOC_SPECS:
            kb_id = kb_ids[spec.filename]
            trace = _retrieve(
                client,
                base_url,
                headers,
                query=spec.query,
                kb_ids=[kb_id],
                max_security_level=spec.security_level,
            )
            candidates = trace.get("final_candidates") or []
            content = "\n".join(str(item.get("content") or "") for item in candidates)
            if not candidates:
                _fail(f"检索无结果：{spec.filename} query={spec.query}")
            if trace.get("is_refused"):
                _fail(
                    f"相关检索被误拒答：{spec.filename} top_score={trace.get('top_score')} "
                    f"threshold={trace.get('refusal_reason')}"
                )
            missing = [token for token in spec.expected_tokens if token not in content]
            if missing:
                _fail(f"检索结果缺少关键词 {missing}：{spec.filename}")
            summary["retrieval"].append(
                {
                    "filename": spec.filename,
                    "top_score": trace.get("top_score"),
                    "candidates": len(candidates),
                    "bm25_backend": trace.get("bm25_backend"),
                }
            )

        # ACL：低密级查询 L2/L3 知识库必须被数据库前置过滤并拒答
        for filename in ("L2_ops_refund_policy.md", "L3_finance_confidential_policy.md"):
            trace = _retrieve(
                client,
                base_url,
                headers,
                query="高管薪酬与退款审批机密",
                kb_ids=[kb_ids[filename]],
                max_security_level=1,
            )
            candidates = trace.get("final_candidates") or []
            if candidates and not trace.get("is_refused"):
                _fail(f"ACL 越权：低密级检索命中 {filename}")
            summary["acl"].append(
                {"filename": filename, "candidates": len(candidates), "is_refused": bool(trace.get("is_refused"))}
            )

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Deterministic Stub RAG E2E")
    parser.add_argument(
        "--base-url",
        default=os.getenv("RAG_API_BASE_URL", "http://127.0.0.1:8000"),
        help="Python AI 引擎地址",
    )
    parser.add_argument("--admin-key", default=os.getenv("ADMIN_API_KEY", ""), help="管理端 X-Admin-Key")
    parser.add_argument("--allow-real-embedding", action="store_true", help="允许真实 Embedding/Rerank 模型")
    args = parser.parse_args()

    summary = run(args.base_url, args.admin_key, require_stub=not args.allow_real_embedding)
    print("[OK] Stub RAG E2E passed")
    for item in summary["retrieval"]:
        print(f"  - {item['filename']}: top_score={item['top_score']} candidates={item['candidates']}")
    print(f"  - ACL checks: {summary['acl']}")


if __name__ == "__main__":
    main()
