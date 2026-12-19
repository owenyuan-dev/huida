# Huida v2.1 SSE / 检索压测基线（2026-12-19）

> 工具：k6 v0.49.0
> 目标：Python AI 引擎单实例（`LLM_PROVIDER=stub`、`EMBEDDING/RERANK=stub`、真实 ParadeDB）
> 脚本：`scripts/load/chat_stream.js`、`scripts/load/retrieve.js`
> 原始摘要：`docs/notes/load-chat_stream-*.json`、`load-retrieve-*.json`

## 1. `/api/v1/chat/stream`

| 并发 VUs | 请求数 | 错误率 | P50 | P95 | 首字节 P50 | 首字节 P95 |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 10 | 183 | 0% | 820 ms | 1089 ms | 1.4 ms | 11.5 ms |
| 50 | 206 | 0% | 4110 ms | 5268 ms | 2.2 ms | 150 ms |
| 100 | 215 | 0% | 6340 ms | 12450 ms | 10.7 ms | 173 ms |

## 2. `/api/v1/debug/retrieve`

| 并发 VUs | 请求数 | 错误率 | P50 | P95 |
| :---: | :---: | :---: | :---: | :---: |
| 10 | 199 | 0% | 754 ms | 1024 ms |
| 50 | 219 | 0% | 3833 ms | 4921 ms |
| 100 | 262 | 0% | 5377 ms | 10013 ms |

## 3. 结论

- 单实例在 10 并发下 SSE/检索均保持亚秒级 P50；50 并发开始明显排队，100 并发 P95 超过 8s（SSE）/3s（检索）阈值。
- 首字节延迟在 SSE 场景保持低值（P50 1.4–10.7ms），说明瓶颈在单实例事件循环/检索并发，而非连接建立。
- **扩容建议**：单实例建议 20–40 并发 SSE；更高并发横向扩展 `api` 副本，并共享 Redis/ParadeDB；同时监控 `huida_llm_latency_seconds` 与 `http_request_duration_seconds`。
- 本次使用 Stub 模型，真实 LLM 延迟会显著高于该基线；生产容量需按真实模型 P95 重新评估。

## 4. 复现

```bash
# 启动 Stub API（示例端口 18001）
LLM_PROVIDER=stub EMBEDDING_PROVIDER=stub RERANK_PROVIDER=stub \
  uv run uvicorn huida.api.main:app --host 127.0.0.1 --port 18001

for v in 10 50 100; do
  k6 run -e VUS=$v -e DURATION=15s -e BASE_URL=http://127.0.0.1:18001 \
    -e ADMIN_API_KEY=... --summary-export=docs/notes/load-chat_stream-$v.json \
    scripts/load/chat_stream.js
  k6 run -e VUS=$v -e DURATION=15s -e BASE_URL=http://127.0.0.1:18001 \
    -e ADMIN_API_KEY=... --summary-export=docs/notes/load-retrieve-$v.json \
    scripts/load/retrieve.js
done
```
