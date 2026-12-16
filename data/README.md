# 语料

评测语料**不随公开仓库分发**（PDF 版权与体积原因）。公开克隆中 `data/raw/` 为空，`eval/golden_set.jsonl` 仍保留题目、页码与关键词，便于审阅评测设计；复跑前请自行准备以下 3 份文件并放入 `data/raw/`：

- `caict-ai-whitepaper-2022.pdf`：中国信通院《人工智能白皮书（2022年）》
- `caict-trustworthy-ai-2021.pdf`：中国信通院《可信人工智能白皮书（2021年）》
- `scanned-product-manual.pdf`：合成扫描件《智检通操作手册》（可自行生成，用于 OCR/表格解析评测）

原始文件放 `data/raw/`（已 gitignore，不入库）；解析后的 markdown 放 `data/parsed/`。

## 复跑校验

```bash
# 1. 将上述 3 份 PDF 放入 data/raw/ 并启动 ParadeDB + Redis
docker compose -f infra/docker-compose.yml up -d --wait

# 2. 执行 40 题消融（结果写入 eval/results/）
uv run python eval/run_ablation.py --groups E0,E1,E2,E3,E4,E5
```

若仅需验证检索/安全逻辑而不跑真实语料，可使用 CI 的 `mock` 模式：

```bash
uv run python eval/run_agent_eval.py --mode mock
```
