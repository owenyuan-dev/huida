# Huida（慧答）双量化评测套件（40 题 RAG 消融 + 30 题内网 Agent 安全评测）

本目录沉淀了 Huida v2 的两套独立可复现评测管线：
1. **40 题 Hybrid RAG 消融实验（`E0–E5`）**：验证页级视觉 OCR、ParadeDB 混合检索（pgvector HNSW + Jieba BM25 + RRF）、跨文档多样性、Cross-Encoder Rerank 与防幻觉拒答的量化收益；
2. **30 题单企业内网 Agent 安全评测（`mock` CI 门禁 + `live` 真服务端到端）**：验证部门 RBAC / 密级 ACL 隔离、Safe Text2SQL 攻击拦截、MCP 业务操作与 HITL 大额退款人工审批恢复闭环。

## 文件说明

- `golden_set.jsonl`：**40 条**基于 `data/raw/` 3 份真实企业语料人工校对的标准评测集（`fact` 12 + `scanned_table` 12 + `cross_section` 8 + `unanswerable` 8）。**公开仓库不附带原始 PDF**，复跑前请按 [`data/README.md`](../data/README.md) 自行准备语料。
- `metrics.py` & `run_ablation.py`：计算 IR 指标（`Recall@5` / `MRR@5` / `NDCG@5`）、异源裁判 RAGAS 四维指标与拒答 F1，结果落盘至 `eval/results/ablation_summary.json` 与 `eval/results/ablation_report.md`。
- `agent_eval_cases.jsonl`：**30 条**单企业内网 Agent 用例（`rag_acl` 6 + `analytics_sql` 8 + `ops_mcp` 6 + `hybrid_hitl` 5 + `security_adversarial` 5）。
- `run_agent_eval.py`：支持 `--mode mock`（零外部依赖、用于 CI 确定性回归）与 `--mode live`（直连真实 Java Gateway `:8090` → Python AI Engine `:8000` → ParadeDB + 真实 LLM，默认落盘至独立的 `agent_eval_live_summary.json` / `agent_eval_live_report.md`，不覆盖 CI Mock 基线）。

## 常用命令

```bash
# 1. 40 题 Hybrid RAG 消融实验
uv run python eval/run_ablation.py --groups E0,E1,E3,E4 --limit 8     # 8 题快速冒烟
uv run python eval/run_ablation.py --groups E0,E1,E2,E3,E4,E5        # 全量 40 题六组消融

# 2. 30 题 Agent 离线确定性评测（CI 门禁，零外部依赖）
uv run python eval/run_agent_eval.py --mode mock

# 3. 30 题 Agent 真实环境 Live 评测（需先启动 ParadeDB + Redis + Java :8090 + Python :8000 + 灌入示范知识库）
uv run python eval/run_agent_eval.py --mode live --gateway-url http://127.0.0.1:8090 --limit 5   # 5 题冒烟
uv run python eval/run_agent_eval.py --mode live --gateway-url http://127.0.0.1:8090             # 全量 30 题（落盘至 agent_eval_live_report.md）
```
