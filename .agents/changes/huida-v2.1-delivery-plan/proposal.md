# Huida v2.1 交付与季度加固（Proposal）

> 变更标识：`huida-v2.1-delivery-plan`
> 状态：`PLANNED — 待启动 Wave 0`
> 创建时间：2026-12-19
> 风险等级：**High Risk**（认证、生产配置、数据库迁移、发布门禁）
> 关联计划：[`docs/DEVELOPMENT-PLAN.md`](../../../docs/DEVELOPMENT-PLAN.md)
> 关联路线图：[`docs/OPENSOURCE-BENCHMARK-AND-V2.1-ROADMAP.zh-CN.md`](../../../docs/OPENSOURCE-BENCHMARK-AND-V2.1-ROADMAP.zh-CN.md)

## 1. 背景

Huida Phase 0–4 已收官，双后端、密级 ACL、悲观锁、HITL、CI 与三档部署均已具备。v2.1 需要把“能演示”推进到“真实链路可验证、生产可运维、证据可复现”，当前仍存在以下缺口：

- `PythonAiClient.fetchAllKbs()` 漏传 `X-Admin-Key`，生产开启 Admin Key 后 Agent RAG 会静默返回空结果。
- `mcp_server` 绑定 `127.0.0.1` 且缺少 HTTP 鉴权中间件，Docker 跨容器不可达，外部请求默认落入 `public` 上下文。
- 生产环境缺少演示账号与默认 JWT 密钥的启动期硬门禁；边缘未阻断 `/internal/*`。
- 生产 Agent 仍回退到模板拼接与 48 字符伪流式；30 题评测只有 Mock 报告。
- HITL 发起人端缺少终态回推或线程状态查询。
- `public_guard.py` 在 async 路由内使用同步 Redis；文档解析重启后可能卡在 `processing`。
- 两端只有 health，缺少 Prometheus 指标；建表仍依赖 `schema.sql` 自举。

## 2. 目标

1. P0 安全红线清零：RAG 鉴权、MCP 跨容器与鉴权、演示账号门禁、`/internal/*` 阻断。
2. 真 LLM 综合与真 Token 流式：替换模板拼接与伪流式，保留离线降级兜底。
3. 真实评测证据：确定性 Stub RAG E2E + 30 题双后端 Live 评测报告。
4. 跨角色 HITL 闭环：发起人可在主管批准/驳回后看到最终恢复答复。
5. 生产可靠性：异步 Redis、解析重启自愈、契约/依赖清理、最小可观测。
6. v2.1 发布收口：RC 全栈 CI、文档证据链、Release Notes、回滚演练。

## 3. 非目标 / Explicit No-Go

- 不抽跨项目工具包，不做微前端。
- 不引入多租户 SaaS 模型，不在 `huida` 内部自造复杂组织架构/RBAC 管理后台。
- 不为后台强行补全量 i18n；v2 后台明确中文单语。
- 不在缺少基线数据前调优检索参数或更换向量库。
- 不把 AGPL/GPL 源码拷入主仓；外部工具只通过 Sidecar/HTTP 协作。
- 不为了指标引入完整 Grafana/Tempo 常驻栈；保留可选 observability Profile。

## 4. 方案

### 4.1 推进方式

- 按 `docs/DEVELOPMENT-PLAN.md` 的 Wave 0–6 顺序推进。
- 同一时间只允许一个任务处于 `in-progress`；当前 Wave 通过门禁后才启动下一 Wave。
- P2 全部排在 RC 之后；G5 前冻结 P2，避免核心期被迁移、压测、可访问性挤占。
- 任务编号、依赖与验收标准以计划文档为准，本目录 `tasks.md` 是进度事实源。

### 4.2 Wave 划分

| Wave | 主题 | 核心产出 |
| :---: | :--- | :--- |
| 0 | 基线与去重 | HEAD/CI/E2E 基线、`H-A4`/`V2.1-C4` 合并、Stub/Live fixture |
| 1 | P0 安全与生产护栏 | RAG 鉴权、MCP、演示账号、`/internal/*`、生产密钥 |
| 2 | 真流式与路由 | `synthesize_fn`、Token 流式、LLM 路由兜底、多轮摘要 |
| 3 | 证据链与 HITL | 确定性 RAG E2E、30 题 Live 报告、HITL 发起人闭环、夜间回归 |
| 4 | 可靠性与契约 | `redis.asyncio`、解析自愈、契约清理、指标、离线 OCR 契约 |
| 5 | 发布候选 | v2.1 RC 全栈 CI、文档证据链、Release Notes、回滚演练 |
| 6 | 季度加固 | 版本化迁移、压测、axe、SBOM、i18n 决策、API 策略 |

### 4.3 高风险控制

- **认证与权限**：RAG Admin Key、MCP `X-Internal-Token`、生产账号门禁必须同时有 Java/Python 测试或联调证据。
- **生产配置**：`APP_ENV=production` 下默认密钥、默认口令、演示账号必须启动失败；开发环境保留明确警告。
- **真流式**：限时攻坚；若受阻，保留离线模板兜底并单独立项，不允许用伪流式冒充完成。
- **数据库迁移**：任何表结构变更前先落 `HU-60` 版本化迁移；迁移前快照，空库/旧库双路径测试。
- **发布门禁**：无最新 Live 报告、无回滚演练、无全栈 E2E 时不得发布。

## 5. 验收

- Wave 0–6 的 `tasks.md` 全部勾选，且每个 Wave 门禁通过。
- 标准门禁：`uv run ruff check`、`uv run pytest --cov=huida`、`mvn -f gateway-java/pom.xml test`、`pnpm --dir web type-check`、`pnpm --dir web build`。
- 全栈门禁：`e2e-ci` 全绿；`agent_eval_live_report.md` 为最新真实报告。
- 发布前：公开仓库无模板元信息、无死依赖、无敏感信息；回滚步骤走通。

## 6. 回滚

- 生产护栏改动通过环境变量回退；默认密钥门禁仅在 `prod` Profile 硬失败。
- MCP / 边缘规则按配置回退；保留旧监听方式作为应急开关。
- 真流式保留离线模板兜底；模型侧异常时降级但不伪装 Token 流。
- 数据库迁移按备份快照恢复；RC 失败按 Release Notes 回退镜像与配置。

## 7. 风险与依赖

| 风险 | 应对 |
| :--- | :--- |
| Live 评测依赖真实模型 Key 与成本 | 限定一次全量 + 一次复跑；报告入仓；费用计入当期预算 |
| 真流式改造不确定性高 | 限时攻坚；离线模板兜底；不允许伪流式收口 |
| 评测环境不稳定 | 先用确定性 Stub 固化环境，再跑 Live |
| 数据库迁移风险 | `HU-60` 条件前置；迁移前快照；空库/旧库双路径测试 |
| E2E 抖动 | Docker 确定性环境；失败保留 trace/screenshot；禁止靠重试掩盖 |
| 范围蔓延 | G5 前冻结 P2；新增需求进入季度加固池 |

## 8. 关联文档

- [v2.1 交付与开发计划](../../../docs/DEVELOPMENT-PLAN.md)
- [开源对标与 v2.1 路线图](../../../docs/OPENSOURCE-BENCHMARK-AND-V2.1-ROADMAP.zh-CN.md)
- [项目路线图](../../../docs/PROJECT-ROADMAP.md)
- [公网上线 Runbook](../../../docs/public-launch-runbook.zh-CN.md)
