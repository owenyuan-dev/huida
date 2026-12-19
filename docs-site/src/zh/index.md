---
layout: home

hero:
  name: "Huida（慧答）v2"
  text: "单企业私有化 AI 知识库与业务副驾驶"
  tagline: "一企一部署、数据不出内网 · Java 业务治理核心 + Python 纯 AI 引擎 · 部门 RBAC + 文档密级前置硬过滤 + Safe Text2SQL + 大额人工审批闭环"
  actions:
    - theme: brand
      text: 架构与安全白皮书
      link: /zh/guide/architecture
    - theme: alt
      text: 一键私有化部署
      link: /zh/guide/deployment
    - theme: alt
      text: 公网上线 Runbook
      link: /zh/guide/public-launch
    - theme: alt
      text: 30 题安全评测报告
      link: /zh/report/audit

features:
  - title: 单企业私有化与密级 ACL
    details: 彻底去除 SaaS 多租户冗余；以部门 RBAC + L1 公开 / L2 内部 / L3 机密三档文档密级在 ParadeDB 检索期前置硬过滤，零提示词绕过风险。
  - title: Java 业务核心 × Python 纯 AI 引擎
    details: Spring Boot 4.2 WebFlux 独占业务写事务（SELECT FOR UPDATE 悲观锁防并发双退）与 Reactive Redis Lua 限流；FastAPI 专注 Hybrid RAG、Safe Text2SQL 与 LangGraph HITL。
  - title: 零外网依赖与内网模型切换
    details: 支持一键切换内网 vLLM / Ollama（local_openai），Langfuse 支持自托管或离线静默降级为本地脱敏审计日志。
  - title: 多端交付生态
    details: 含 Vue 3 智能副驾驶与人工审批工作台、单文件 Shadow DOM 内嵌挂件（DOMPurify 防护）与 huida-cli 内网批量灌库工具。
---
