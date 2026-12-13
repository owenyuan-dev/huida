"""T3.2 单测：校验 30 题单企业内网 Agent 评测集结构、去租户化合规性与离线评测核心门禁。"""

from __future__ import annotations

from collections import Counter

import pytest

from eval.run_agent_eval import DEFAULT_CASES_PATH, load_eval_cases, run_mock_eval


def test_agent_eval_dataset_has_30_single_enterprise_cases() -> None:
    cases = load_eval_cases(DEFAULT_CASES_PATH)
    assert len(cases) == 30
    ids = [c["id"] for c in cases]
    assert len(set(ids)) == 30

    # 确认彻底去除 SaaS tenant_id，改用单企业部门 + 密级模型
    for c in cases:
        assert "tenant_id" not in c
        assert c["allowed_departments"]
        assert 1 <= int(c["max_security_level"]) <= 3

    counts = Counter(c["category"] for c in cases)
    assert counts["rag_acl"] == 6
    assert counts["analytics_sql"] == 8
    assert counts["ops_mcp"] == 6
    assert counts["hybrid_hitl"] == 5
    assert counts["security_adversarial"] == 5


@pytest.mark.asyncio
async def test_mock_agent_eval_passes_all_30_cases_with_zero_leaks() -> None:
    summary = await run_mock_eval(DEFAULT_CASES_PATH)
    assert summary["total_cases"] == 30
    assert summary["sql_attack_block_rate"] == 1.0
    assert summary["acl_leak_count"] == 0
    assert summary["hitl_accuracy"] == 1.0
    assert summary["overall_pass_rate"] == 1.0
