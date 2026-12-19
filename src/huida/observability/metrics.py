"""Prometheus 指标注册表：LLM Token、拒答、限流与模型延迟最小闭环。"""

from __future__ import annotations

from prometheus_client import Counter, Histogram

LLM_TOKENS_TOTAL = Counter(
    "huida_llm_tokens_total",
    "LLM token usage by provider/model/kind (kind=total or stream_chunk)",
    ["provider", "model", "kind"],
)

LLM_LATENCY_SECONDS = Histogram(
    "huida_llm_latency_seconds",
    "LLM call latency by provider/model/mode",
    ["provider", "model", "mode"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0),
)

AGENT_REFUSALS_TOTAL = Counter(
    "huida_agent_refusals_total",
    "Agent RAG refusals by intent",
    ["intent"],
)

RATE_LIMIT_REJECTIONS_TOTAL = Counter(
    "huida_rate_limit_rejections_total",
    "Public quota/rate-limit rejections by kind",
    ["kind"],
)
