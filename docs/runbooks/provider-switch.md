# 模型 Provider 切换手册

## 1. 支持的 Provider

| Provider | 用途 | 关键变量 |
| :--- | :--- | :--- |
| `volcengine` | LLM / 多模态 | `ARK_API_KEY`、`ARK_LLM_MODEL` |
| `dashscope` | LLM / Embedding / Rerank / OCR | `DASHSCOPE_API_KEY` |
| `zhipu` | LLM / Embedding / Rerank | `ZHIPU_API_KEY` |
| `deepseek` | LLM / Judge | `DEEPSEEK_API_KEY` |
| `local_openai` | 内网 vLLM / Ollama | `LOCAL_OPENAI_BASE_URL` |
| `stub` | 仅 CI/离线验证，生产禁用 | `LLM_PROVIDER=stub` |

## 2. 切换步骤

1. 修改 `.env.production` 中 `LLM_PROVIDER` / `EMBEDDING_PROVIDER` / `RERANK_PROVIDER` / `OCR_PROVIDER`。
2. 配置对应 API Key 或内网地址。
3. 重启 AI 引擎：
   ```bash
   docker compose --env-file .env.production -f docker-compose.yml -f docker-compose.prod.yml up -d api
   ```
4. 验证：
   ```bash
   curl -sS http://127.0.0.1:8000/api/v1/health | jq .providers
   ```
5. 跑 3–5 条代表性问题，确认引用、SQL、审批链路。

## 3. 回滚

- 恢复上一版 `.env.production` 并重启 `api`。
- 若新 Provider 不可用，系统会自动按 `resolve_provider()` 回退到已配置 Key 的 Provider；不会静默使用 `stub`（生产禁用）。
