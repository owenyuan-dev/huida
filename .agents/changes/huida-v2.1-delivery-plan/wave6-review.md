# Wave 6 审查记录（季度加固）

> 审查时间：2026-12-19
> 审查范围：HU-60 ~ HU-67
> 结论：**PASS（远端 CI/夜间连续证据待推送与日程累积）**

## 1. 任务实现与证据

| 任务 | 实现 | 验收证据 |
| :--- | :--- | :--- |
| **HU-60** | `schema_migrations` + `schema.sql` 基线 + `migrations/NNNN_*.sql` + SHA-256 校验和 + advisory lock；空库自动建表，旧库登记基线；新增 `0002_document_progress_and_feedback.sql` | `scripts/check_migrations.py` 实跑：空库 baseline+0002、旧库基线登记、重复执行幂等；API 重启成功 |
| **HU-61** | k6 `chat_stream.js` / `retrieve.js`，支持固定 VUs；10/50/100 并发基线归档 | [load-baseline-2026-12-19.md](../../../docs/notes/load-baseline-2026-12-19.md)：SSE 10VU P50 820ms/P95 1089ms；100VU P50 6340ms/P95 12450ms；检索 10VU P50 754ms/P95 1024ms |
| **HU-62** | 引入 `@axe-core/playwright`，覆盖登录/知识库/审批/线索/评测 5 页；修复 heading/aria/图标/对比度；键盘完成审批主流程 | axe 3 项测试全通过；键盘审批通过 |
| **HU-63** | 基础镜像固定 digest；CI 新增 Trivy fs 扫描（HIGH/CRITICAL 阻断）+ SPDX SBOM；e2e 中增加镜像 Trivy 扫描 | `.github/workflows/ci.yml` 的 `supply-chain-ci` + `Trivy image scan`；Dockerfile digest 已固定 |
| **HU-64** | README/Roadmap 写死 v2 后台中文单语，保留 Naive UI locale 基础设施 | 中英文 README 与 `docs/PROJECT-ROADMAP.md` 已更新 |
| **HU-65** | Python/Java `/api/*` 返回 `X-API-Version: v1`；弃用策略文档与 `Deprecation/Sunset` 头入口 | `test_api_version_header_is_stable_for_v1`；Java 登录测试断言；`docs/API-VERSIONING.zh-CN.md` |
| **HU-66** | `scripts/reset_demo_data.py` 一键恢复订单/审批/知识库演示态 | 本地实跑：订单+审批 reset，4 份制度文档重新入库并检索通过 |
| **HU-67** | 备份恢复、证书轮换、Provider 切换、容量规划四份 Runbook | `docs/runbooks/` 四份手册 + 索引链接 |

## 2. 门禁结果

| 门禁 | 结果 |
| :--- | :--- |
| Ruff | ✅ clean |
| Pytest | ✅ 153 passed / 67.66% |
| Maven | ✅ 29 passed |
| Web type-check / build | ✅ 通过 |
| 迁移空库/旧库双路径 | ✅ 通过，重复执行幂等 |
| axe 5 页 | ✅ 无 serious/critical；键盘审批通过 |
| 两端 metrics | ✅ Python `/metrics`、Java `/actuator/prometheus` 200 |
| API 版本头 | ✅ Python + Java 均返回 `X-API-Version: v1` |
| 压测基线 | ✅ 10/50/100 并发归档 |

## 3. 备注

- Trivy/SBOM 的远端 CI 执行需推送后在 GitHub Actions 观察。
- 夜间 HITL 连续多日绿灯与 14 天产物仍需日程累积。
