# kb-qa-enterprise-gateway（Phase 2 · Spring Boot 3 企业业务治理网关）

基于 **Spring Boot 3 + WebFlux + JJWT** 实现的轻量级企业业务网关，体现企业级 **“Java 业务治理与 Python AI/RAG 算法引擎解耦”** 微服务架构。

## 核心职责
1. **JWT 认证**：`POST /api/gateway/auth/login` 签发 HMAC-SHA256 令牌（演示账号：`admin` / `rd_user` / `ops_user` / `guest`，密码均为 `123456`）
2. **RBAC 部门知识库前置过滤**：按登录角色可访问的 `department_code` 与请求 `kb_ids` 取交集，强制注入下游 Python FastAPI，杜绝跨部门越权检索
3. **非阻塞 SSE 流式透传**：基于 `WebClient` + `Flux<DataBuffer>` 零缓冲转发 `/api/v1/chat/stream`
4. **滑动窗口限流与审计日志**：按用户每分钟限流保护云端大模型额度，记录审计日志

## 本地运行与测试
```bash
cd gateway-java
mvn test
mvn spring-boot:run
```
