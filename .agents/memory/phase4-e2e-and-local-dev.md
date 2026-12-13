# Phase 4 实连 E2E 与本地联调踩坑沉淀

> 归属：`huida-v2-roadmap`（Phase 4 实连 ParadeDB/Redis/百炼 LLM 与 Playwright 浏览器全链路走查，已归档）

- **Pydantic `BaseSettings` 被本地 `.env` 污染**：开发者本地创建 `.env` 后，`tests/` 中直接调用 `Settings(...)` 会隐式读取 `.env` 中的 `LOCAL_OPENAI_API_KEY` 等变量导致离线断言失败；所有单元测试构造 `Settings` 时必须传 `_env_file=None`。
- **Agent 节点拒答优先级**：当检索结果已触发明确权限/数据拒答条件时，`answer` / 路由判断中 `refusal` 必须优先于低置信度 `clarification`，避免将越权拒答误降级为“请补充细节”。
- **本地 `:8090` 宿主机 Nginx 冲突**：macOS 本机若宿主机 Nginx 监听 IPv4 `:8090`，Java 网关本地开发需显式绑 `--server.address=127.0.0.1 --server.port=8091`，并同步对齐 `.env`（`JAVA_GATEWAY_URL`）与 `web/.env.development`（`VITE_GATEWAY_PROXY_TARGET`）；Docker 内部网络拓扑保持 `gateway:8090` 不变。
- **Corepack 交互挂起**：本机直接跑 `pnpm --dir web build` 若触发 Corepack 下载确认会挂起；本地验证使用 `cd web && ./node_modules/.bin/vue-tsc --noEmit && ./node_modules/.bin/vite build` 稳定通过。
- **HITL 待审批 UI 自动切页**：收到 `approval_card` 后，前端工作台右侧检查面板需自动切至对应审批 Tab 并提供清晰待审引导文案，避免审批卡折叠在非激活页签中被用户忽略。
