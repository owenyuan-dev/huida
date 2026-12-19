# 仓库目录结构

```text
huida/
├── gateway-java/                # Java Spring Boot 4.0 WebFlux 业务治理核心（:8090）
│   ├── src/main/java/com/huida/gateway/
│   │   ├── biz/                 # BizRepository + RefundService（SELECT FOR UPDATE 悲观锁）
│   │   ├── controller/          # Auth / RagProxy / AgentProxy / Approval / InternalBiz
│   │   ├── filter/              # RequestTraceFilter（X-Request-ID 全链路追踪）
│   │   ├── integration/         # PythonAiClient（WebClient SSE 零缓冲透传 + resume 回调）
│   │   └── security/            # JwtService + RbacUserStore + Reactive Redis Lua 限流
│   └── Dockerfile               # 多阶段非 root JRE 21 镜像
├── src/huida/                   # Python 3.12 FastAPI 纯 AI 引擎（:8000）
│   ├── agent/                   # LangGraph 状态机、路由、节点、HITL 服务与 Java 桥接客户端
│   ├── api/                     # FastAPI 路由、Agent SSE、Fail-Closed 鉴权中间件
│   ├── db/                      # schema.sql（含 security_level）、agent_biz_schema.sql、repository.py
│   ├── generation/              # 溯源问答与语义缓存
│   ├── observability/           # X-Request-ID 结构化脱敏日志 + 离线友好 Langfuse 追踪
│   ├── providers/               # 多云 + local_openai（vLLM/Ollama）统一抽象
│   ├── retrieval/               # Hybrid RAG（稠密向量 + ParadeDB BM25 + RRF + Rerank + ACL 硬过滤）
│   └── text2sql/                # sqlglot 只读/部门权限 AST 守卫 + readonly_analyst 自愈执行器
├── mcp_server/                  # FastMCP 异步 httpx 桥接服务（:8020，零直连数据库）
├── web/                         # Vue 3 + Naive UI 管理台、Agent 副驾驶与人工审批工作台
├── packages/
│   ├── sdk/                     # @huida/sdk 跨端零依赖流式 SDK
│   ├── widget/                  # @huida/widget 单文件 Shadow DOM 内嵌挂件
│   ├── cli/                     # @huida/cli 企业内网批量灌库命令行工具
│   └── uni_modules/huida-chat/  # 小程序 / uni-app 组件
├── eval/                        # 40 题 RAG 消融 + 30 题单企业内网 Agent 安全评测
├── docs-site/                   # VitePress 开源文档站
├── Dockerfile.api               # Python 多阶段非 root 生产镜像
└── docker-compose.yml           # 默认双后端私有化一键编排
```
