# 技术选型与系统架构设计方案（定稿）

> 对应论文：《基于 RAG 的企业知识库问答系统关键技术研究与实现》（计算机科学与技术本科，国家开放大学广州分部）
> 更新日期：2026-12-02
> 定位：既作为工程落地的架构蓝图，也直接作为论文 **第 3 章（需求分析与系统设计）** 与 **第 4 章 4.1（开发环境与技术选型）** 的方案论证依据。

---

## 一、选型总体原则与约束

1. **云端轻量化、零本地 GPU 依赖**：本地开发机无独立显卡，模型推理（OCR、Embedding、Rerank、LLM）全部采用云端托管 API，应用层与数据库通过 Docker Compose 部署于普通 CPU 云服务器（2C4G / 4C8G），兼顾低成本与可复现性。
2. **多云协同 + 以 DeepSeek 为生成核心 + 跨厂商异源评估**：主力问答生成采用火山方舟 Agent Plan 托管的 `DeepSeek-V4.1-Flash`（兼顾订阅包月零额外按量费用与极速响应），检索三大件（`qwen-vl-ocr`、`text-embedding-v4`、`qwen3-rerank`）与 RAGAS 异源裁判（`qwen-plus`）采用阿里云百炼，并同时兼容智谱 BigModel，天然规避同源模型自评偏见（Self-Preference Bias）并验证多云解耦能力。
3. **模型无关（Model-Agnostic）与私有化平滑演进**：通过抽象 Provider 层与 OpenAI 兼容协议封装全部模型调用，开发/演示期走云端 API，企业内网私有化交付时仅修改 `.env` 即可无缝切换至 vLLM / Ollama 本地开源模型。
4. **业务治理与 AI 算法解耦（双阶段演进）**：
   - **Phase 1（毕设核心闭环）**：Vue 3 前端直连 Python FastAPI（RAG 算法引擎），优先保证核心功能、真实评测集与消融实验数据按期落地；
   - **Phase 2（企业扩展增强）**：在前端与 FastAPI 之间引入 Spring Boot 3 企业业务网关，负责用户认证（JWT）、部门/角色 RBAC 权限过滤、审计日志、限流及 SSE 流式透传。
5. **可控成本**：优先利用阿里云百炼（华北 2 北京）90 天新人免费额度（开启“免费额度用完即停”）+ 已有智谱套餐，全周期 API 总成本控制在约 0~15 元。

---

## 二、全栈技术选型定稿总表

| 架构层级 | 定稿选型 | 备选 / 对照方案 | 选型核心理由（论文方案论证要点） |
|---|---|---|---|
| **前端界面** | **Vue 3 + TypeScript + Vite + Naive UI**（基于 `jekip/naive-ui-admin` 精简二开） | React + shadcn/ui、Streamlit | 具备成熟企业级中后台布局与权限骨架，结合自身前端工程经验可高质实现 SSE 流式问答、引用溯源高亮及检索调试对比台，保障评分权重最高（30 分）的“系统实现”章节 |
| **后端核心（Phase 1）** | **Python 3.12 + FastAPI + `uv`**（原生分层管线，不引入重型封装框架） | LangChain、LlamaIndex、纯 Spring Boot | 原生 Python 实现分块、BM25、RRF 融合、重排与拒答全流程，无框架黑盒、核心算法代码透明可控，且与 RAGAS 自动化评测 100% 共享同一代码库 |
| **企业网关（Phase 2 扩展）** | **Spring Boot 3（Java 17/21）+ WebClient SSE 透传** | 单体 FastAPI | 体现企业级“业务治理（Java）与 AI 算法推理（Python）解耦”的微服务架构；支持 JWT/RBAC 知识库权限下推过滤与问答审计 |
| **文档解析层** | **阿里云百炼 `qwen-vl-ocr`**（主力）+ **`PyMuPDF`（fitz）**（文本抽取基线 / PDF 转页图） | 智谱 `glm-ocr`、MinerU、Docling | `qwen-vl-ocr` 针对中文复杂版面、合并单元格表格、公式与扫描件深度优化；配合 `PyMuPDF` 逐页渲染可保留精确页码元数据用于引用溯源，并天然形成“传统文本抽取 vs 视觉 OCR”对比实验 |
| **文本分块策略** | ① 递归字符分块（Baseline）<br>② **Markdown 结构化父子块（Parent-Child）**<br>③ **Contextual Retrieval 上下文增强分块** | 固定长度切分、纯语义分块 | 兼顾检索粒度精准（小块召回）与生成语义完整（回传父块），并引入上下文前缀摘要解决切片孤立丢失主语问题，构成第 5 章核心消融维度 |
| **向量嵌入模型** | **阿里云百炼 `text-embedding-v4`**（默认 1024 维，支持 64~2048 变维，8K 上下文） | 智谱 `embedding-3`、开源 `Qwen3-Embedding-0.6B` / `BGE-M3` | 中文语义检索表现优异，支持变维压缩便于开展维度-精度-存储权衡分析；华北 2 新人赠 100 万免费 Token |
| **数据存储与混合检索** | **ParadeDB**（PostgreSQL 18 + `pgvector 0.8.6` HNSW + `pg_search 0.27` 中文 Jieba BM25）<br>*兜底：`pgvector` + Python `jieba/rank-bm25`* | Qdrant + PG 双库、Milvus + ES | 单库同时承载业务元数据、稠密向量索引与真实中文 BM25 倒排索引，一条 SQL 完成混合检索与 RRF（$k=60$）融合，无双库同步延迟，天然支持关系型权限 `WHERE` 条件前置过滤 |
| **精排重排序** | **阿里云百炼 `qwen3-rerank`**（可配置切换智谱 `rerank`） | 本地 `bge-reranker-base` / `v2-m3` | Cross-Encoder 深度交互打分，单次最多支持 500 候选，中文细粒度相关性排序能力强，单价仅 0.5 元/M 且含 100 万免费额度，无显卡约束 |
| **大语言模型（生成）** | **火山方舟 Agent Plan `deepseek-v4.1-flash`**（支持一键切换 `deepseek-v4-pro` / `kimi-k3.1-pro` / `glm-5.3` / 阿里云 `qwen-plus`） | 智谱 `glm-5.3-flash`（横向对照） | 长上下文指令遵循严谨、低幻觉、逻辑归纳与 `[1][2]` 规范引用能力突出，且依托订阅包月套餐实现零额外按量费用 |
| **评估与可观测** | **RAGAS**（阿里云百炼 `qwen-plus` / 火山 `kimi-k3.1-pro` 异源裁判）+ **经典 IR 指标**（Recall@K / MRR@K / NDCG@K）+ **Langfuse** | 人工抽检、TruLens | 检索侧 + 生成侧 + 拒答率 + 端到端延迟多维定量评估；跨厂商异源裁判消除同源模型自评偏见；Langfuse 全链路追踪耗时与 Token 成本 |
| **交付部署** | **Docker + Docker Compose**（Nginx 静态托管前端 + FastAPI + ParadeDB + 可选 Spring Boot） | 裸机部署、Kubernetes | 一键私有化/云端部署，直接满足毕业设计光盘提交“完整源程序与可运行使用说明”要求 |

---

## 三、费用预算与成本控制方案

按本科毕设完整周期（约 200 页 PDF 语料、100 条 Golden Set 评测集、6 组消融实验 + 开发调试与答辩演示）估算：

| 资源项 | 平台与计费方式 | 预估用量 | 预计费用（RMB） |
|---|---|---|---|
| `qwen-vl-ocr` 文档解析 | 阿里云百炼（输入 0.3 / 输出 0.5 元/M） | ~200 页 PDF（入库 1~2 次） | < 1 元 |
| `text-embedding-v4` 向量化 | 阿里云百炼（华北 2 赠 100 万，超出 0.5 元/M） | ~150 万 Token | 0 ~ 0.5 元 |
| `qwen3-rerank` 重排序 | 阿里云百炼（华北 2 赠 100 万，超出 0.5 元/M） | ~500 万 Token | 0 ~ 2 元 |
| `deepseek-v3` 问答生成 | 百炼赠 100 万；超额后切 DeepSeek 官方空闲 5 折 | ~200 万输入 + 30 万输出 | 0 ~ 8 元 |
| RAGAS 评估裁判 | 复用已有智谱 `glm-5.3-flash` 套餐（异源） | ~1000 万输入 + 150 万输出 | 0 ~ 5 元 |
| 云服务器（仅答辩前 1~2 月） | 普通 CPU 2C4G / 4C8G 轻量服务器（开发期全本地跑） | 1~2 个月 | 30 ~ 99 元 |
| **合计** | — | — | **API 约 0~15 元；含云服务器约 30~115 元** |

> **实操防坑清单**：
> 1. 开通阿里云百炼时务必选择 **华北 2（北京）** 地域，并在控制台打开 **“免费额度用完即停”**；
> 2. 跑 100 题批量消融实验时，先在 10 题小样本上校验脚本无误再全量跑，避免重复扣费；
> 3. 解析后的 Markdown 与 Embedding 结果持久化落库，实验切换检索/重排策略时复用已有索引，不重复解析与向量化。

---

## 四、系统总体架构设计（双阶段演进）

```mermaid
flowchart TB
    subgraph Client["表现层（前端）"]
        UI["Naive UI Admin (Vue 3 + TS + Vite)\n知识库管理 | 流式溯源问答 | 检索对比调试台 | 评测看板"]
    end

    subgraph Gateway["Phase 2 扩展：企业业务治理层（Spring Boot 3）"]
        GW["JWT 认证 & RBAC 部门权限 | 知识库归属管理 | 审计日志 | 限流 | WebClient SSE 透传"]
    end

    subgraph Core["Phase 1 核心：RAG 算法引擎层（Python 3.12 + FastAPI）"]
        direction TB
        Ingest["离线索引管线\nPyMuPDF转页 → qwen-vl-ocr解析 → 结构化父子分块/上下文增强 → Embedding入库"]
        Query["在线问答管线\nQuery改写/过滤 → 稠密向量+中文BM25双路召回 → RRF融合 → qwen3-rerank精排 → 阈值拒答/DeepSeek流式生成+页码溯源"]
        Provider["Model Provider 抽象层（OpenAI 兼容协议）\n配置驱动切换：阿里云百炼 / DeepSeek 官方 / 智谱 / 本地 vLLM"]
        Eval["评估与可观测模块\nRAGAS（异源裁判）+ IR指标脚本 + Langfuse Trace"]
    end

    subgraph Storage["数据存储层（ParadeDB / PostgreSQL 18）"]
        DB["单库一体化存储\n业务元数据表 + document_chunks表（pgvector HNSW + pg_search Jieba BM25）"]
    end

    subgraph CloudAPI["云端大模型服务层"]
        Bailian["阿里云百炼\nDeepSeek-V3 | qwen-vl-ocr | text-embedding-v4 | qwen3-rerank"]
        Zhipu["智谱 BigModel\nglm-5.3-flash（RAGAS异源裁判 & 对比组）"]
    end

    UI -->|"Phase 1 直连 / Phase 2 经网关"| GW
    GW -->|"REST + SSE + kb_ids权限过滤"| Core
    UI -.->|"Phase 1 开发阶段直连"| Core
    Ingest --> Provider
    Query --> Provider
    Eval --> Provider
    Ingest --> DB
    Query --> DB
    Provider --> Bailian
    Provider --> Zhipu
```

---

## 五、核心数据库与接口契约设计（预留 Java 扩展位）

- **Embedding 维度统一约定**：阿里云百炼 `text-embedding-v4` 与智谱 `embedding-3` 均原生支持自定义输出维度，系统统一配置 `EMBEDDING_DIMENSIONS=1024`，确保数据库 `child_chunks.embedding vector(1024)` 在切换云端 Provider 时无需重建表结构。
- **ParadeDB 中文检索语法**：采用 `paradedb/paradedb:latest` 镜像（内置 `pgvector` 与 `pg_search`），中文倒排索引使用 `pdb.jieba` 分词器；同时在应用层实现自动探测机制，若运行环境降级为普通 `pgvector` 镜像则自动回退至 Python `jieba + rank-bm25`，保障零环境阻塞。

### 5.1 ParadeDB 核心表设计（单库兼顾检索与权限）

1. **`knowledge_bases`（知识库表）**：`id`, `name`, `description`, `department_code`（为 Phase 2 RBAC 预留）, `created_at`
2. **`documents`（文档表）**：`id`, `kb_id`, `filename`, `file_hash`, `page_count`, `parse_engine`（`pymupdf` / `qwen-vl-ocr`）, `chunk_strategy`（`recursive` / `parent_child` / `contextual`）, `status`, `created_at`
3. **`parent_chunks`（父块表）**：`id`, `doc_id`, `kb_id`, `heading_path`（标题层级路径）, `page_start`, `page_end`, `content`
4. **`child_chunks`（子块检索表——双索引核心）**：
   - `id`, `parent_id`, `doc_id`, `kb_id`, `page_no`
   - `content`（原始子块文本）、`contextual_prefix`（上下文摘要前缀，用于 Contextual Retrieval 实验）
   - `search_text`（供 `pg_search` 构建中文 Jieba BM25 索引）
   - `embedding vector(1024)`（供 `pgvector` 构建 HNSW 余弦相似度索引）
5. **`qa_logs`（问答与审计日志表）**：`id`, `user_id`, `kb_ids`, `question`, `answer`, `citations_json`, `retrieved_chunks_json`, `latency_ms`, `is_refused`, `trace_id`（关联 Langfuse）, `created_at`

### 5.2 SQL 内双路召回 + RRF 融合核心逻辑（论文第 4 章核心算法）

- **Dense 路**：按 `WHERE kb_id = ANY(:kb_ids)` 前置过滤，`embedding <=> :query_vec` 取 Top-$N$（如 $N=20$），记录排名 $r_{\text{dense}}(d)$；
- **Sparse 路**：同 `WHERE kb_id = ANY(:kb_ids)`，`pg_search`（Jieba 分词 BM25）取 Top-$N$（如 $N=20$），记录排名 $r_{\text{bm25}}(d)$；
- **RRF 融合**：在 SQL CTE 中按倒数排名融合公式计算综合分：
  $$\text{RRF}(d) = \frac{1}{k + r_{\text{dense}}(d)} + \frac{1}{k + r_{\text{bm25}}(d)} \quad (k = 60)$$
- **精排与父块回溯**：取 RRF Top-20 子块送入 `qwen3-rerank` 打分，若最高分低于拒答阈值 $\tau$ 则触发拒答，否则取 Top-5 子块并回溯其 `parent_chunks` 去重拼接，连同文档名、页码组装 Prompt 送入 `DeepSeek-V3` 流式生成。

### 5.3 前后端及 Phase 2 统一 API 契约

- `POST /api/v1/kbs` / `GET /api/v1/kbs`：知识库增删改查
- `POST /api/v1/documents/upload`：上传 PDF 并触发异步解析与索引（支持选择解析引擎与分块策略）
- `GET /api/v1/documents/{doc_id}/chunks`：查看解析 Markdown 与切片详情（供前端预览）
- `POST /api/v1/chat/stream`（**SSE 流式**）：接收 `question`、`kb_ids`、策略开关（`retrieval_mode`: `dense`/`bm25`/`hybrid`, `use_rerank`: `bool`, `chunk_strategy`），依次推送 `status`（检索阶段进度）→ `citations`（溯源元数据与各路得分）→ `delta`（流式文本）→ `done`
- `POST /api/v1/debug/retrieve`：检索策略调试接口（返回 Dense / BM25 / RRF / Rerank 四阶段完整候选与得分变化，支撑前端“检索调试对比台”）
- `GET /api/v1/eval/summary`：返回离线消融实验与 RAGAS 评测汇总数据（支撑前端“评测看板”）

---

## 六、前端 `naive-ui-admin` 精简与页面规划

克隆 `jekip/naive-ui-admin` 后移除所有演示页与 Mock，仅保留认证、路由、多主题骨架，聚焦实现 4 个核心页面：

1. **知识库与文档管理页**：知识库列表、PDF 拖拽上传、解析状态轮询、原文 Markdown 与 Chunk 分块对照抽屉；
2. **智能问答与溯源页**：左侧会话记录、中间 SSE 流式对话与检索阶段状态条、点击 `[1][2]` 角标在右侧抽屉高亮对应原文段落与 PDF 页码；
3. **检索策略对比调试页**：同一问题并排或切换查看「纯向量 vs 混合检索 vs 混合+重排」的 Top-K 召回内容与得分变化（答辩现场直观验证关键技术价值）；
4. **评测结果与模型配置页**：可视化展示消融实验柱状图/雷达图（RAGAS 4 指标 + Recall@5 + 延迟对比）与当前 Provider 状态。
