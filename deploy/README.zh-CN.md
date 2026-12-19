# Huida 最小可观测抓取与告警阈值

## 1. 抓取方式

将 `deploy/prometheus.yml` 挂载到内网 Prometheus：

```yaml
scrape_configs:
  - job_name: huida-gateway
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["gateway:8090"]
  - job_name: huida-ai-engine
    metrics_path: /metrics
    static_configs:
      - targets: ["api:8000"]
```

- `/actuator/prometheus` 与 `/metrics` 仅在内网容器网络开放；Nginx / Caddy 已对公网返回 403。
- 不要求常驻 Grafana/Tempo；Prometheus 单容器即可完成最小抓取。

## 2. 关键指标

| 指标 | 含义 | 建议阈值 |
| :--- | :--- | :--- |
| `http_server_requests_seconds` / `http_request_duration_seconds` | 网关 / AI 引擎 HTTP 延迟 | P95 > 3s 告警 |
| `http_server_requests_total{status=~"5.."}` | 5xx 错误率 | 5 分钟错误率 > 5% 告警 |
| `huida_llm_tokens_total` | LLM Token 消耗（total / stream_chunk） | 日环比 > 200% 关注成本 |
| `huida_llm_latency_seconds` | LLM 调用延迟 | P95 > 20s 告警 |
| `huida_agent_refusals_total` | Agent RAG 拒答次数 | 5 分钟占比 > 30% 告警 |
| `huida_rate_limit_rejections_total` | 限流拒绝次数 | 5 分钟 > 20 次关注攻击/容量 |
| `jvm_memory_used_bytes` | Java 堆内存 | > 85% 堆上限告警 |

## 3. 最小告警示例

```yaml
groups:
  - name: huida-minimal
    rules:
      - alert: HuidaGateway5xxHigh
        expr: sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m])) / clamp_min(sum(rate(http_server_requests_seconds_count[5m])), 1) > 0.05
        for: 5m
        labels: { severity: warning }
      - alert: HuidaAiP95Slow
        expr: histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le)) > 3
        for: 10m
        labels: { severity: warning }
      - alert: HuidaRefusalRateHigh
        expr: sum(rate(huida_agent_refusals_total[5m])) / clamp_min(sum(rate(huida_llm_tokens_total[5m])), 1) > 0.3
        for: 10m
        labels: { severity: info }
```
