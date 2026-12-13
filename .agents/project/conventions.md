# Huida（慧答）— 工程约定与验证命令（Conventions）

> 最后校准：2026-12-13

## 1. 常用开发、校验与评测命令

| 场景 | 命令 | 说明 |
| :--- | :--- | :--- |
| 启动基础依赖（DB + Redis） | `docker compose up -d paradedb redis` | 仅启动 ParadeDB/PostgreSQL（`5433`）+ Redis（`6379`）供本地开发 |
| 全栈一键私有化启动 | `docker compose up -d --build` | 启动全量 6 服务双后端拓扑（Nginx 入口 `8088`） |
| Python 环境同步 | `uv sync --python 3.12 --python-preference only-managed` | 规避本机不兼容系统 Python 路径，锁死 Python 3.12 |
| Python 静态检查 | `uv run ruff check src tests eval mcp_server` | 行宽 110，遵循 `pyproject.toml` 规则 |
| Python 单元测试 | `uv run pytest` | 覆盖 `tests/` 全部核心、ACL、Text2SQL 守卫、评测与加固测试 |
| Agent 30 题离线评测 | `uv run python eval/run_agent_eval.py --mode mock` | 校验路由、ACL 隔离、SQL 注入拦截（真实 SQLite）与 HITL |
| RAG 消融基线评测 | `uv run python eval/run_ablation.py` | 回归 `eval/golden_set.jsonl` 检索召回与 MRR |
| Java 网关测试（`gateway-java/`） | `mvn -f gateway-java/pom.xml -B test` | Spring Boot 3.4 WebFlux 单测与 Reactor 测试（JDK 17/21 兼容） |
| 管理后台检查（`web/`） | `cd web && ./node_modules/.bin/vue-tsc --noEmit && ./node_modules/.bin/vite build` | 规避 Corepack 交互阻塞；CI 环境等价 `pnpm --dir web type-check && pnpm --dir web build` |
| 挂件检查（`packages/widget/`） | `pnpm --dir packages/widget build` | `vue-tsc --noEmit` + Shadow DOM 单文件 UMD 打包 |
| CLI 工具检查（`packages/cli/`） | `pnpm --dir packages/cli build` | TypeScript 编译与 `@huida/cli` 产物检查 |
| 文档站构建（`docs-site/`） | `pnpm --dir docs-site build` | VitePress 生产构建与死链检查 |
| AI 底座体检与脱敏扫描 | `node scripts/ai-hooks/doctor.mjs && node scripts/ai-hooks/scan-sensitive.mjs` | 一键校验 AGENTS/Hooks/Adapter/规则防漂移/敏感信息 |

## 2. 生成物禁手改清单

- 锁文件：`uv.lock`、`web/pnpm-lock.yaml`、`packages/widget/pnpm-lock.yaml`、`packages/cli/pnpm-lock.yaml`、`docs-site/pnpm-lock.yaml`（仅通过包管理器更新）
- 构建输出目录：`web/dist/*`、`packages/*/dist/*`、`gateway-java/target/*`、`docs-site/.vitepress/dist/*`

## 3. 核心编码与提交约定

- **Python 后端**：统一使用 `uv` + Pydantic v2 + 原生 `async` 驱动，禁止在 `async def` 中调用 `requests` / `time.sleep`；单测实例化 `Settings(...)` 必须显式传 `_env_file=None` 防本地 `.env` 污染。
- **Vue 3 前端与挂件**：统一 `<script setup lang="ts">`；`<KeepAlive>` 页面必须在 `onDeactivated` 释放 SSE/轮询；`packages/widget/` 通过 `?inline` 注入 CSS 到 Shadow DOM 且所有 `v-html` 经 `DOMPurify.sanitize` 净化。
- **pnpm v11 构建脚本白名单**：需运行 native postinstall（如 `esbuild`）的子包通过 `pnpm-workspace.yaml` 的 `allowBuilds` 声明（`package.json` 的 `pnpm.onlyBuiltDependencies` 在 pnpm v11 已废弃）。
- **密钥与精准提交**：所有密钥与数据库连接串仅通过根目录 `.env`（已 `.gitignore`）注入，绝不写入文档、记忆或代码仓库；工作区有未归类文件时使用 `git commit --only <paths>` 精准提交。
