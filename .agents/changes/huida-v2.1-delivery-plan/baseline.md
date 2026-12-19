# Wave 0 基线记录（HU-00）

> 记录时间：2026-12-19T08:58Z
> 记录人：Codex（自动化基线采集）
> 事实源：当前工作区 + GitHub Actions + 本地门禁命令输出

## 1. 版本基线

| 项目 | 值 |
| :--- | :--- |
| 工作区 HEAD | `996bf69 docs(roadmap): add OSS benchmark matrix and v2.1 roadmap` |
| `origin/main` | `801ad51 test(web): cover knowledge leads eval pages in e2e` |
| 相对远端 | `ahead 1`（HEAD 为纯文档提交） |
| 未提交变更 | `docs/PROJECT-ROADMAP.md`、`docs/README.md`、`docs/README.zh-CN.md`、本任务目录、`docs/DEVELOPMENT-PLAN.md` |
| Python | 3.12.3 |
| Java | Temurin 21.0.12.1（CI 另覆盖 JDK 17） |
| Node / pnpm | v24.20.0 / 12.29.0 |

## 2. CI 基线

`Huida v2 Fullstack CI` 在 `801ad51`（`origin/main`）上的最近一次完整运行为 success：

- Run ID：`50432037880`
- Workflow：`Huida v2 Fullstack CI`
- 结论：`success`（Java 双 JDK、Python Ruff/Pytest/Eval、Web/Widget/CLI、治理扫描、文档站、公网上线资产、浏览器 E2E 全绿）
- 时间：2026-12-19T02:30:43Z

HEAD `996bf69` 仅新增路线图文档，未改动可执行代码；Wave 1 完成后再触发一次完整 CI 复验。

## 3. 本地门禁基线

| 门禁 | 命令 | 结果 |
| :--- | :--- | :--- |
| Ruff | `uv run ruff check src tests eval mcp_server` | ✅ All checks passed |
| Pytest | `uv run pytest -q --cov=huida --cov-report=term-missing --cov-fail-under=60` | ✅ 122 passed；覆盖率 66.73% |
| Maven | `mvn -f gateway-java/pom.xml -B test` | ✅ BUILD SUCCESS |
| Web type-check | `./node_modules/.bin/vue-tsc --noEmit` | ✅ 无类型错误 |
| Web build | `./node_modules/.bin/vite build` | ✅ built in 16.83s |
| 浏览器 E2E | CI `e2e-ci` job | ✅ 以 run `50432037880` 为准（本地未重复启动全栈） |

## 4. 基线结论

- G0 基线冻结完成：HEAD、CI、本地门禁与 E2E 证据均可追溯。
- 工作区存在计划文档与索引变更，属于 v2.1 交付计划初始化，不包含业务代码修改。
- Wave 1 将以本基线为对照，所有 P0 改动必须保持上述门禁全绿。
