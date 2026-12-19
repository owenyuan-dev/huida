# 演示数据一键重置

## 用法

```bash
# 仅重置订单与审批
DATABASE_URL=postgresql://huida:...@127.0.0.1:5433/huida \
  uv run python scripts/reset_demo_data.py --skip-knowledge

# 同时恢复演示知识库（需 API 与 ADMIN_API_KEY）
DATABASE_URL=postgresql://huida:...@127.0.0.1:5433/huida \
RAG_API_BASE_URL=http://127.0.0.1:8000 \
ADMIN_API_KEY=... \
  uv run python scripts/reset_demo_data.py
```

## 执行内容

- 清空 `approval_tasks`。
- 将 9 条演示订单恢复为 seed 状态（completed/paid/shipped）。
- 可选：调用 `scripts/stub_rag_e2e.py` 重新灌入 4 份演示制度文档并验证检索/ACL。

> 生产环境请勿在业务高峰执行；建议先做数据库快照。
