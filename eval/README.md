# 评测集与 E0–E5 消融实验管线

对应论文 **第 5 章（系统测试与实验分析）** 的完整量化评估资产。

## 文件说明

- `golden_set.jsonl`：**40 条**基于 `data/raw/` 3 份真实企业语料人工校对的标准评测集，均衡覆盖四类题型：
  - `fact`（12 题）：信通院两份白皮书中的精确政策、数字、模型与算法事实
  - `scanned_table`（12 题）：扫描件《智检通操作手册 V2.3》中的系统要求、安全规范、4×4 角色权限矩阵表格及 FAQ（专门检验视觉 OCR 解析价值）
  - `cross_section`（8 题）：跨章节与跨文档综合归纳题
  - `unanswerable`（8 题）：知识库外无答案拒答题（量化防幻觉与拒答 F1）
- `metrics.py`：经典 IR 指标（`Recall@5` / `MRR@5` / `NDCG@5`）、异源裁判 RAGAS 四维指标（`Context Precision` / `Context Recall` / `Faithfulness` / `Response Relevancy`）、引用角标覆盖率与拒答 F1
- `run_ablation.py`：一键运行 E0–E5 递进消融实验，结果自动落盘到 `eval/results/ablation_summary.json`（供前端评测看板实时渲染）与 `eval/results/ablation_report.md`（可直接复用为论文表 5-3）

## 常用命令

```bash
# 快速 8 题冒烟验证（四类题型各抽 2 题）
uv run python eval/run_ablation.py --groups E0,E1,E3,E4 --limit 8

# 跑完整 40 题六组消融（填好阿里云百炼 DASHSCOPE_API_KEY 后推荐跑全量作为论文最终数据）
uv run python eval/run_ablation.py --groups E0,E1,E2,E3,E4,E5
```
