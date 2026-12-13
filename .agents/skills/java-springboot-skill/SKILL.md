---
name: java-springboot-skill
description: Use when writing, refactoring, or reviewing Java 17/21 and Spring Boot 3.x microservices, REST controllers, transactional business logic, MyBatis/JPA data access, or WebFlux AI SSE gateways.
metadata:
  applicable_flavors: "backend-java,fullstack"
---

# Java 21 & Spring Boot 3.x 企业级工程规范

## 1. 分层架构与对象严格隔离

- **标准分层**：
  - `Controller`：仅做路由映射、`@Valid` 参数校验、权限注解与统一响应包装，零业务逻辑。
  - `Service`：核心业务编排与事务边界。
  - `Manager / Integration`（可选）：封装第三方 RPC / AI 引擎调用、Redis 缓存组合与降级熔断（**严禁包裹在长数据库事务内**）。
  - `Mapper / Repository`：纯数据持久化访问。
- **对象边界铁律**：
  - 入参用 `XxxReqDTO`（推荐使用 Java `record` + Jakarta Bean Validation `@NotBlank/@NotNull/@Size`）；
  - 出参用 `XxxRespVO`（**雪花 `Long` 主键必须配置 `@JsonSerialize(using = ToStringSerializer.class)` 序列化为字符串，防前端 JS `Number` 精度丢失！**）；
  - 数据库实体 `XxxDO / Entity` 严禁直接暴露到 Controller 层入参或出参。
- **依赖注入**：强制采用**构造器注入**（`final` 字段 + Lombok `@RequiredArgsConstructor`），新代码禁止字段 `@Autowired`（利于不可变性与无容器单测）。

## 2. `@Transactional` 事务四大红线（高频线上事故源）

1. **必须显式指定 `rollbackFor = Exception.class`**：Spring 默认仅对 `RuntimeException` 与 `Error` 回滚，受检异常不写 `rollbackFor` 会导致事务静默提交脏数据。
2. **禁止同类自调用绕过代理**：同一类内 `this.methodB()` 调用带 `@Transactional` 的方法不会经过 Spring AOP 代理，事务完全失效；须拆分独立 Service 或通过代理对象调用。
3. **严禁“大事务”（事务内严禁调外部 HTTP / RPC / MQ 同步等待 / 大模型接口）**：先在事务外准备数据或落本地消息表（Transactional Outbox），把 `@Transactional` 锁表时间压缩到毫秒级纯 DB 操作，防止连接池耗尽。
4. **金额精度红线**：所有金额、费率计算一律使用 `BigDecimal`（字符串构造 + 显式指定 `RoundingMode`），严禁 `double / float`。

## 3. ORM（MyBatis-Plus / JPA）与高并发规范

- **严禁循环查库（N+1 问题）**：禁止在 `for` 循环中逐条调用 `mapper.selectById`；必须收集 ID 集合后分批（每批 ≤ 500）`selectBatchIds` 并在内存转 `Map` 组装；JPA 关联关系一律显式 `FetchType.LAZY` 并用 `@EntityGraph` / `JOIN FETCH` 按需抓取。
- **分页安全上限**：列表接口必须强制校验 `pageSize <= 100`，防止恶意传入 `pageSize=1000000` 打崩 JVM 堆内存。
- **WebFlux AI 网关透传（与 Python AI 引擎协同时）**：透传下游 `text/event-stream` 流式响应必须使用非阻塞 `WebClient` 返回 `Flux<ServerSentEvent<String>>`，严禁在 Reactor 线程内调用 `.block()`；若 WebFlux 应用混用阻塞 JDBC / `@Transactional` 短事务（如悲观锁审批落库），必须显式切换至 `Schedulers.boundedElastic()` 且在事务提交后再调用下游 `WebClient`。

## 4. 全局异常处理与日志追踪
- 统一由 `@RestControllerAdvice` 捕获 `MethodArgumentNotValidException`、业务 `BizException(ErrorCode)` 与兜底 `Exception`，响应体统一带 `code / message / data / traceId`（通过 MDC 透传 `X-Request-ID`）。
