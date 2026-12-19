---
layout: home

hero:
  name: "Huida (慧答) v2"
  text: "Private Enterprise AI Knowledge Base & Agent Copilot"
  tagline: "Single-enterprise on-prem architecture with Java business governance, Python pure AI engine, department/security-level ACL pre-filtering, Safe Text2SQL, and HITL approvals."
  actions:
    - theme: brand
      text: Quickstart
      link: /guide/installation
    - theme: alt
      text: Public Launch
      link: /guide/public-launch
    - theme: alt
      text: 简体中文
      link: /zh/

features:
  - title: Single-Enterprise Private Security
    details: Zero SaaS multi-tenancy bloat. Enforce department RBAC + L1/L2/L3 document security-level SQL pre-filtering and one-click local vLLM/Ollama air-gapped inference.
  - title: Dual-Backend Separation (Java + Python)
    details: Spring Boot 4.0 WebFlux owns JWT/RBAC, Reactive Redis Lua rate limiting, audit logs, and SELECT FOR UPDATE refund locks; Python FastAPI owns Hybrid RAG, Safe Text2SQL, and LangGraph HITL.
  - title: Embeddable Ecosystem
    details: Vue 3 Admin Copilot & Approval Workbench, single-file Shadow DOM UMD widget with DOMPurify XSS protection, and huida-cli batch ingestion tool.
---
