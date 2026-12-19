# Wave 5 审查记录（发布候选与开源门面）

> 审查时间：2026-12-19
> 审查范围：HU-50 / HU-51 / HU-52 / HU-53
> 结论：**PASS（本地 RC 证据齐全；GitHub 远端 CI 需推送后复验）**

## 1. 任务实现与证据

| 任务 | 实现 | 验收证据 |
| :--- | :--- | :--- |
| **HU-50** | 最新代码重启双后端后复跑全量门禁、Stub RAG E2E、Live 30 题、Playwright 11 套件、跨角色 HITL | Ruff / Pytest 152 / Maven 29 / Web build / docs build 全绿；Stub RAG 通过；Live **30/30**；Playwright **11/11**；HITL 批准+驳回通过 |
| **HU-51** | README 中英文更新为 152 tests / 67.95%、Java 29、Live 30/30 与 P50/P95；文档站审计页同步 Live 运行上下文 | `README.md`、`README.zh-CN.md`、`docs-site/src/report/audit.md`、`docs-site/src/zh/report/audit.md` 已更新 |
| **HU-52** | 新增 `docs/RELEASE-NOTES-v2.1.0.md`；新增回滚演练记录 `docs/runbooks/rollback-drill-v2.1.0.md` | DB `pg_dump` 808KB + `pg_restore --list` 139 TOC；生产 Compose 配置插值 286 行；健康基线 4 端点 200 |
| **HU-53** | 新增 `docs/OPEN-SOURCE-RELEASE-CHECKLIST.md`；清理模板 README/CHANGELOG/页脚/构建标题；移除模板元数据与死依赖 | `check-ai-rules` 47 files / 0 errors；`scan-sensitive` 通过；`check_public_launch` 通过；`rg naive-ui-admin|jekip|vue-quill` 仅剩路线图历史任务描述 |

## 2. RC 验证矩阵

| 项目 | 结果 |
| :--- | :--- |
| Python Ruff / Pytest | ✅ 152 passed / 67.95% |
| Java Maven | ✅ 29 passed（含 Prometheus 端点与限流指标） |
| Web type-check / build | ✅ 通过（23.68s） |
| Docs-site build | ✅ build complete（10.72s） |
| Stub RAG E2E | ✅ 4 文档真实入库 + 检索 + ACL |
| Live 30 题 | ✅ 30/30，P50 1388ms / P95 2520ms |
| Playwright | ✅ 11/11（auth / Admin BFF / approvals / reject / knowledge / leads / eval） |
| 跨角色 HITL | ✅ 批准与驳回终态均可见 |
| 两端 metrics | ✅ Python `/metrics` 200；Java `/actuator/prometheus` 200 |
| 公网上线资产 | ✅ 通过 |

## 3. 发布材料

- Release Notes：`docs/RELEASE-NOTES-v2.1.0.md`
- 回滚演练：`docs/runbooks/rollback-drill-v2.1.0.md`
- 开源检查清单：`docs/OPEN-SOURCE-RELEASE-CHECKLIST.md`
- Live 报告：`eval/results/agent_eval_live_report.md`
- 指标抓取：`deploy/prometheus.yml`、`deploy/README.zh-CN.md`

## 4. 仍需人工确认

- 公开仓库地址、Issue 模板、CI 徽章链接。
- GitHub Actions `e2e-ci` 在推送后的远端复验。
- HU-33 夜间工作流连续多日绿灯与 14 天产物。
- 生产发布窗口完成一次镜像级回滚演练并记录时间戳。
