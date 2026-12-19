# Wave 4 审查记录（生产可靠性与契约闭环）

> 审查时间：2026-12-19
> 审查范围：HU-40 / HU-41 / HU-42 / HU-43 / HU-44
> 结论：**PASS**

## 1. 任务实现与证据

| 任务 | 实现 | 验收证据 |
| :--- | :--- | :--- |
| **HU-40** | `public_guard.py` 迁移到 `redis.asyncio`，`_hit` / `enforce_public_quota` 全异步；chat/contact/agent 路由 `await`，同步问答与联系表单 DB 写入移入 `run_in_threadpool` | `test_public_guard.py` 全异步用例通过；`rg "^import redis"` 仅剩 `redis.asyncio` |
| **HU-41** | 启动时将 `processing/indexing` 统一标记失败；列表/状态查询执行超时扫描；新增 `POST /api/v1/documents/{id}/retry` 一键重试；知识库页面新增“重试解析”按钮 | `test_document_retry.py` 覆盖成功派发、409 非失败状态、400 原文件缺失；Web type-check 通过 |
| **HU-42** | 重新生成 `openapi.d.ts`，`rag.ts` / `agent.ts` 直接消费生成类型；移除 `langchain-mcp-adapters`、`langchain-openai`、`mcp_server` 的 `psycopg/pydantic`、Web `@vueup/vue-quill` 与模板 `repository/bugs/homepage`；挂件 `suggested_questions` 改为 `WIDGET_SUGGESTED_QUESTIONS` 配置驱动 | `test_config_production.py` 覆盖 JSON / 管道分隔解析；`uv.lock` / `pnpm-lock.yaml` 同步清理；Web build 通过 |
| **HU-43** | Java 接入 Actuator + Micrometer Prometheus，限流拒绝计数 `huida_rate_limit_rejections_total`；Python 接入 FastAPI instrumentator 与 LLM Token / 延迟 / 拒答 / 限流指标；新增 `deploy/prometheus.yml` 与阈值文档；边缘阻断 `/actuator/*`、`/metrics` | Java `/actuator/prometheus` 200 并包含 JVM 指标；`RateLimiterMetricsTests` 验证拒绝计数；Python `/metrics` 200 并含业务指标；Nginx/Caddy 校验通过 |
| **HU-44** | `PageOCREngine` 协议扩展点；`OCRProvider`（云端）与 `DoclingPageOCR`（离线）双实现；`OCR_ENGINE=cloud|docling` 切换；Docling 未安装时明确失败；输出可行性结论 | `test_ocr_contract.py` 覆盖协议实现与 fail-closed；`docs/notes/docling-offline-ocr.md` 给出 Sidecar 方案与资源评估 |

## 2. 门禁结果

| 门禁 | 结果 |
| :--- | :--- |
| `uv run ruff check src tests eval mcp_server scripts` | ✅ All checks passed |
| `uv run pytest --cov=huida --cov-fail-under=60` | ✅ 152 passed，覆盖率 67.95% |
| `mvn -f gateway-java/pom.xml test` | ✅ BUILD SUCCESS（含 `/actuator/prometheus` 200） |
| `pnpm --dir web type-check` / `build` | ✅ 通过，built in 16.44s |
| Nginx / Caddy / 公网上线资产 | ✅ `nginx -t`、`caddy validate`、`check_public_launch.py` 全通过 |
| Python `/metrics` | ✅ 200，含 `huida_llm_tokens_total`、`huida_agent_refusals_total`、`huida_rate_limit_rejections_total` |
| Java `/actuator/prometheus` | ✅ 200，含 `jvm_` 指标 |

## 3. 审查备注

- `management.defaults.metrics.export.enabled=true` 显式写入主/测试配置，避免测试上下文默认关闭 Prometheus 导出。
- 指标端点仅限容器内网抓取，边缘 Nginx/Caddy 已返回 403。
- Docling 不进入主镜像，避免 RAG-Only/Lite 体积与模型分发负担；离线客户按 Sidecar 接入。
