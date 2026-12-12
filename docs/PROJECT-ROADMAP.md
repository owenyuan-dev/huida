# Huida（慧答）v2 整体规划、阶段性里程碑与整合梳理指南

> **版本**：v2.0 统一品牌基线（2026-12-12）
> **启动排期**：**第二战役（Week 5–8｜2027.01.09 – 2027.02.04，在 `tutoro-ai-v2` 收官后集中推进）**
> **仓库定位**：**ToB 企业私有化 / 一行嵌入 AI 知识库与业务副驾驶旗舰开源仓**（兼作 2027 春招广深 Python AI 全栈/FDE 主武器 + 未来 Buildly 官网 B 端高客单价交付母版）

---

## 一、 品牌统一与资产吸纳清单（原 `AskNest` + 旧 `huida` 合二为一）

| 模块来源 | 现落位路径 | 当前状态 | 后续整合动作（Week 5–8） |
| :--- | :--- | :--- | :--- |
| Python 混合检索与全渠道引擎 | `src/kb_qa/`、`web/`、`gateway-java/`、`packages/sdk/`、`packages/uni-chat/`、`eval/` | ✅ 核心已验证（40 题 RAGAS 消融 + 单测） | 保留全部检索与全渠道资产，在其上叠加 v2 Agent/Text2SQL/MCP/HITL |
| 旧 `huida-service` Shadow DOM 挂件 | `packages/widget/` | 📦 源码已迁入（原对接 Node API） | **Phase 3**：去掉对旧 `@huida/common` 的 workspace 依赖，改接 `packages/sdk` 与 FastAPI SSE 流式接口（保留 Shadow DOM 隔离、亮暗双主题与中英双语） |
| 旧 `huida-app` 批量导入 CLI | `packages/cli/` | 📦 源码已迁入（原对接 Node/Chroma） | **Phase 3**：改造上传命令直连 `huida` FastAPI `/api/v1/knowledge-bases` 与 `/documents` 接口，实现 B 端私有化交付一键批量灌库 |
| 旧 `huida-service` VitePress 文档站 | `docs-site/` | 📦 骨架已迁入 | **Phase 4**：替换为 Huida v2 架构图、双量化评测报告（40 题 RAG + 30 题 Agent）、`<script>` 嵌入指南与 Docker 私有化部署手册，发布至 GitHub Pages |

---

## 二、 四周阶段性演进计划（Week 5 – Week 8｜先跳过，待第 5 周启动）

### Phase 1（Week 5｜01.09 – 01.15）：FastAPI 异步治理 + Text2SQL 安全查数 + 退款悲观锁
- 引入 Redis 令牌桶 Lua 限流与 `X-Request-ID` 结构化日志；
- 完善 `src/kb_qa/text2sql/sql_guard.py`（强制 `tenant_id` 注入重写 + 15+ 条防注入单测）并接通 `readonly_analyst` 只读连接池与错误自愈重试；
- 在订单退款流转中落地 **PostgreSQL 悲观锁（`SELECT ... FOR UPDATE`）防并发重复退款**，记录 `EXPLAIN (ANALYZE, BUFFERS)` 索引调优笔记。

### Phase 2（Week 6｜01.16 – 01.22）：LangGraph 一体化编排（RAG + SQL + MCP）+ 人工审批（HITL）
- 在 `src/kb_qa/agent/` 编排统一多智能体图：复用 `RetrievalEngine`（查制度）+ Text2SQL（查报表）+ `mcp_server`（查订单/库存/发起退款草稿）；
- 接入 `AsyncPostgresSaver` 与金额 ≥ 200 元 `interrupt()` / `Command(resume=...)` 人工审批闭环，加上 `request.is_disconnected()` 断连即停止损。

### Phase 3（Week 7｜01.23 – 01.29）：Langfuse 观测 + 30 题 Agent 评测 + 挂件/CLI/审批台融合
- 接入 Langfuse 全链路 Trace 与 Token 成本面板；将 `eval/agent_eval_cases.jsonl` 扩充至 30 题产出 **《Agent 离线评测报告》**；
- 在 `web/` 增加 Agent 副驾驶与人工审批卡片页面；
- **融合旧 `huida` 资产**：完成 `packages/widget/`（Shadow DOM 挂件）与 `packages/cli/`（批量灌库 CLI）对 FastAPI 新接口的适配。

### Phase 4（Week 8｜01.30 – 02.04，节前收官）：容器化上线 + VitePress 开源文档站 + 演示视频
- 打磨多阶段 Dockerfile、Nginx SSE 零缓冲配置（`proxy_buffering off`）与 GitHub Actions CI，部署公网可体验 Demo 站；
- 更新 `docs-site/` VitePress 开源文档并发布 GitHub Pages，录制 3 分钟「查订单 + 查制度 RAG + 大额退款人工审批」全闭环演示视频。

---

## 三、 项目梳理与避坑建议

1. **暂不急于重命名 Python 内部包路径 `src/kb_qa/`**：`pyproject.toml` 对外项目名已统一为 `huida`，内部导入路径 `kb_qa.*` 在现有 6 套测试与 40 题消融脚本中有上百处引用；在 Week 5 真正开工编码前保持原路径零破坏，避免无意义的纯改名引入回归风险。
2. **与 `packages/widget` / `packages/cli` 清理旧包引用**：这两个从旧 `huida` 迁入的包目前 `package.json` 中还带有 `@huida/common` 或旧 Node 依赖声明，**明确标注为 Phase 3（Week 7）适配对象**，Week 5–6 先全力打透 Python 后端核心引擎即可。
3. **远端仓库对齐**：推荐统一推至你主力账号 `yosancheng` 下的 `git@github.com:yosancheng/huida.git`（或先将旧 `yosancheng/huida-service` 的老 Node 分支存档为 `legacy/v1-node` 后复用），与 `gongzuo / tutoro-ai-v2 / ai-template / dev-efficiency-tools` 保持同一 GitHub 主页矩阵。
