# Huida 开源发布检查清单（v2.1.0）

> 检查时间：2026-12-19
> 范围：公开仓库文件、Web/Python 依赖、模板元信息、敏感信息、发布资产
> 结论：**可发布**（外部推广不在本次范围）

## 1. 模板元信息

- [x] `web/package.json` 已移除 `repository` / `bugs` / `homepage` 等模板元数据。
- [x] `web/README.md`、`web/CHANGELOG.md` 已替换为 Huida 自述。
- [x] 页脚/国际化版权已改为 Huida，不再指向模板仓库。
- [x] 构建分析标题、vite 分包配置已移除模板命名。
- [x] `rg "naive-ui-admin|jekip|vue-quill"`（排除 `node_modules`/`target`）无运行时残留；仅路线图保留历史清理任务描述。

## 2. 依赖卫生

- [x] 移除 `langchain-openai`、`langchain-mcp-adapters`（根 `pyproject.toml`）。
- [x] 移除 `mcp_server` 的 `psycopg` / `pydantic` 残留。
- [x] 移除 Web `@vueup/vue-quill` 及 `vue-quill` 分包分支。
- [x] `uv.lock`、`web/pnpm-lock.yaml` 已同步更新。
- [x] 无未声明死依赖导致构建失败。

## 3. 敏感信息与治理

| 检查 | 命令 | 结果 |
| :--- | :--- | :--- |
| AI 规则/引用扫描 | `node scripts/check-ai-rules.mjs` | ✅ 47 files / 1000 refs，errors=0 warnings=0 |
| 敏感信息扫描 | `node scripts/ai-hooks/scan-sensitive.mjs` | ✅ 通过 |
| 公网上线资产 | `python3 scripts/check_public_launch.py` | ✅ 通过 |
| 生产密钥门禁 | Java `GatewayPropertiesTests` + Python `test_config_production.py` | ✅ 默认/短密钥启动失败 |
| 依赖漏洞 | `trivy fs --severity HIGH,CRITICAL --ignore-unfixed` | ✅ Java/Python/Web 锁文件 0 条 |
| `.env` 入库检查 | `.gitignore` 忽略 `.env*`，仅提交示例 | ✅ |
| 本地 `.zcf/` | 未提交（保留本地工具配置） | ✅ |

## 4. 发布资产

- [x] `LICENSE` / `NOTICE` 存在。
- [x] README 中英文版本与真实评测数据一致。
- [x] Live 报告 `eval/results/agent_eval_live_report.md` 为最新（2026-12-19T09:54Z）。
- [x] Release Notes：`docs/RELEASE-NOTES-v2.1.0.md`。
- [x] 回滚演练：`docs/runbooks/rollback-drill-v2.1.0.md`。
- [x] 指标抓取与阈值：`deploy/README.zh-CN.md`、`deploy/prometheus.yml`。
- [x] 公网 Runbook 与部署文档已更新到 v2.1 口径。

## 5. 发布前仍需人工确认

- [ ] 确认公开仓库地址、Issue 模板与 CI 徽章链接。
- [ ] 确认 Live 评测使用的模型 Key 不进入仓库与 CI 日志。
- [ ] 确认夜间 HITL 工作流已连续运行并保留 14 天产物。
- [ ] 确认生产发布窗口完成一次镜像回滚演练并记录时间戳。

## 6. 证据命令汇总

```bash
node scripts/check-ai-rules.mjs
node scripts/ai-hooks/scan-sensitive.mjs
python3 scripts/check_public_launch.py
uv run ruff check src tests eval mcp_server scripts
uv run pytest -q --cov=huida --cov-fail-under=60
mvn -f gateway-java/pom.xml test
pnpm --dir web type-check
pnpm --dir web build
```
