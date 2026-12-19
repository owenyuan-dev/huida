# 容量规划手册

## 1. 部署档位

| 档位 | 组件 | 建议资源 |
| :--- | :--- | :--- |
| 完整版 | ParadeDB + Redis + Java + Python + MCP + Web | 4–6 GB RAM，4 vCPU |
| Lite | PG + Redis + Java + Python + Web | 2.5–3 GB RAM，2–4 vCPU |
| RAG-Only | PG + Python + Web | 1.5–2 GB RAM，2 vCPU |

## 2. 容量估算

- **文档**：每 1 万页约 0.8–1.5 GB 向量 + 原文存储；预留 2 倍增长空间。
- **并发**：单 Python 实例建议 20–40 个并发 SSE；更高并发横向扩展 `api` 并保持 Redis/DB 共享。
- **LLM**：按 P95 Token/请求 × 日请求量估算成本；`huida_llm_tokens_total` 可直接抓取。
- **Redis**：限流 key 为短 TTL，内存占用随在线用户数线性增长，建议 ≥ 512 MB。
- **连接池**：默认 `DB_POOL_MAX_SIZE=20`、`RETRIEVAL_RECALL_WORKERS=32`；多副本时按 `副本数 × 20 <= 数据库 max_connections - 预留连接` 规划。

## 3. 扩容触发条件

| 指标 | 阈值 | 动作 |
| :--- | :--- | :--- |
| `http_request_duration_seconds` P95 | > 3s 持续 10 分钟 | 扩容 `api` 或检查 DB/LLM |
| CPU | > 70% 持续 15 分钟 | +1 API 副本 / 升配 |
| 内存 | > 85% | 升配或排查缓存 |
| `huida_rate_limit_rejections_total` | 5 分钟 > 20 | 评估攻击或提高配额 |
| 磁盘 | > 75% | 扩容卷 / 归档旧文档 |

## 4. 压测

- 使用 `scripts/load/chat_stream.js` 与 `scripts/load/retrieve.js`（k6）。
- 基线记录归档 `docs/notes/load-*.md`；压测前先执行 `scripts/reset_demo_data.py`。
