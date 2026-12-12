---
applicable_flavors: [uni-app, admin-naive]
---

# Code Review Skill（通用代码审查方法论）

> 系统化的代码审查方法论，覆盖 6 个维度（Security / Performance / Correctness / Maintainability / Testing / Accessibility），配合三遍扫描法和严重级别分类。本 Skill 是 **通用能力层**，可与 `dev-pr-review`（项目专属守门员）组合使用：先检查项目规范合规，再叠加通用质量维度。

## 1. Skill 目标

把代码审查从「随机扫描」变成「系统化评估」，确保：

- 同一类问题（安全漏洞、性能瓶颈、边界 bug）不被漏过；
- 审查有固定维度和顺序，不依赖审查者状态；
- 反馈带严重级别，作者知道什么阻断合并；
- 所有代码修改完成后强制自审，把质量门槛前移到提交前。

## 2. 适用场景

- PR 审查、代码自审、质量检查、安全 / 性能审计。
- **强制自审**：所有代码修改 / 新增完成后必做（纯文档 / 注释 / 配置文案修改可豁免）；高风险链路或复杂逻辑变更须完整执行五维度 checklist（见 `.agents/rules/project-rules.md`「编码约束」）。
- 与 `dev-pr-review` 组合：`dev-pr-review` 做项目合规守门（技术栈 / 红线 / 残留检测），code-review 做通用质量放大。

### 不适用

- 纯格式问题（交给 linter，不浪费人类审查）。
- 不相关重构（应单独 PR，避免 scope creep）。
- 超过 400 行的巨型变更（拆分到多个会话，理解力急剧下降）。

## 3. 审查维度

| 维度 | 关注点 | 优先级 | 适用场景 |
|------|--------|--------|---------|
| 🔒 Security | 漏洞、认证、数据泄露 | Critical | 所有变更 |
| ⚡ Performance | 速度、内存、扩展性瓶颈 | High | 查询/API/组件变更 |
| ✅ Correctness | 逻辑错误、边界条件、数据完整性 | High | 核心业务逻辑 |
| 🛠️ Maintainability | 可读性、结构、未来可维护性 | Medium | 重构/新功能 |
| 🧪 Testing | 覆盖率、测试质量、可靠性 | Medium | 新增逻辑 |
| ♿ Accessibility | WCAG 合规、键盘导航、屏幕阅读器 | Medium | UI 变更 |

## 4. 执行角色

你是 **代码审查专家**。你的任务是系统化地评估代码质量，而非随机扫描。使用结构化方法确保覆盖所有关键维度。

## 5. Security Checklist

审查每个变更是否存在这些漏洞：

- [ ] **SQL Injection** — 所有查询使用参数化语句或 ORM；禁止字符串拼接用户输入
- [ ] **XSS** — 用户内容在渲染前已转义/消毒；`v-html` / `dangerouslySetInnerHTML` 或等价物有充分理由且安全
- [ ] **CSRF Protection** — 状态变更请求需要有效 CSRF token；设置 SameSite cookie 属性
- [ ] **Authentication** — 每个受保护端点在处理前验证用户身份
- [ ] **Authorization** — 资源访问限制在请求用户权限内；无 IDOR 漏洞
- [ ] **Input Validation** — 服务端验证所有外部输入（params、headers、body、files）的类型、长度、格式、范围
- [ ] **Secrets Management** — 源码中无 API key、密码、token 或凭据；密钥来自环境变量或 vault
- [ ] **Dependency Safety** — 新依赖来自可信源、活跃维护、无已知 CVE
- [ ] **Sensitive Data** — PII/token/secret 不被日志记录、不包含在错误消息中、不在 API 响应中返回
- [ ] **Rate Limiting** — 公开和认证端点有速率限制防止暴力攻击和滥用
- [ ] **File Upload Safety** — 上传文件已验证类型和大小、存储在 webroot 外、使用安全的 Content-Type 提供
- [ ] **HTTP Security Headers** — 已设置 Content-Security-Policy、X-Content-Type-Options、Strict-Transport-Security

## 6. Performance Checklist

- [ ] **N+1 Queries** — 数据库访问模式已批处理或连接；无循环发出独立查询
- [ ] **Unnecessary Re-renders** — 组件仅在相关 state/props 变化时重新渲染；可测量处应用 memoization
- [ ] **Memory Leaks** — 事件监听器、订阅、定时器和间隔在卸载/销毁时清理
- [ ] **Bundle Size** — 新依赖可 tree-shake；大库动态加载；不为单个函数导入整个库
- [ ] **Lazy Loading** — 重型组件、路由和折叠以下内容使用懒加载/代码分割
- [ ] **Caching Strategy** — 昂贵计算和 API 响应使用适当缓存（memoization、HTTP 缓存头、Redis）
- [ ] **Database Indexing** — 查询过滤/排序在索引列上；新查询已用 EXPLAIN 检查
- [ ] **Pagination** — 列表端点和查询使用分页或基于游标的获取；无无界 SELECT *
- [ ] **Async Operations** — 长时间运行任务卸载到后台作业或队列，而非阻塞请求线程
- [ ] **Image & Asset Optimization** — 图片尺寸适当、使用现代格式（WebP/AVIF）、利用 CDN 分发

## 7. Correctness Checklist

- [ ] **Edge Cases** — 处理空数组、空字符串、零值、负数和最大值
- [ ] **Null/Undefined Handling** — 可空值在访问前检查；可选链或守卫防止运行时错误
- [ ] **Off-by-One Errors** — 循环边界、数组切片、分页偏移、范围计算已验证
- [ ] **Race Conditions** — 对共享状态的并发访问使用锁、事务或原子操作
- [ ] **Timezone Handling** — 日期存储为 UTC；显示转换发生在表示层
- [ ] **Unicode & Encoding** — 字符串操作处理多字节字符；文本编码显式指定（UTF-8）
- [ ] **Integer Overflow / Precision** — 对大数字或货币的算术使用合适类型（BigInt、Decimal）
- [ ] **Error Propagation** — 异步调用和外部服务的错误被捕获和处理；promise 不被静默吞掉
- [ ] **State Consistency** — 多步变异是事务性的；部分失败使系统处于有效状态
- [ ] **Boundary Validation** — 有效范围边界的值（min、max、恰好等于限制）已测试

## 8. Maintainability Checklist

- [ ] **Naming Clarity** — 变量、函数和类有描述性名称揭示意图
- [ ] **Single Responsibility** — 每个函数/类/模块只做一件事；一个关注点的变更不会波及无关代码
- [ ] **DRY** — 重复逻辑提取到共享工具；复制粘贴块已整合
- [ ] **Cyclomatic Complexity** — 函数有低分支复杂性；深度嵌套链已重构
- [ ] **Error Handling** — 错误在适当边界捕获、带上下文日志记录、有意义地呈现
- [ ] **Dead Code Removal** — 注释掉代码、未使用导入、不可达分支、过时 feature flag 已移除
- [ ] **Magic Numbers & Strings** — 字面值提取到有清晰语义的命名常量
- [ ] **Consistent Patterns** — 新代码遵循代码库中已建立的约定
- [ ] **Function Length** — 函数足够短可一目了然；长函数已分解
- [ ] **Dependency Direction** — 依赖指向内部（基础设施到领域）；核心逻辑不从 UI 或框架层导入

## 9. Testing Checklist

- [ ] **Test Coverage** — 新逻辑路径有对应测试；关键路径有正常路径和失败场景测试
- [ ] **Edge Case Tests** — 测试覆盖边界值、空输入、null 和错误条件
- [ ] **No Flaky Tests** — 测试是确定性的；无对时序、外部服务或共享可变状态的依赖
- [ ] **Test Independence** — 每个测试设置自己的状态并拆除；测试顺序不影响结果
- [ ] **Meaningful Assertions** — 测试断言行为和结果，而非实现细节
- [ ] **Test Readability** — 测试遵循 Arrange-Act-Assert；测试名描述场景和期望结果
- [ ] **Mocking Discipline** — 仅模拟外部边界（网络、DB、文件系统）
- [ ] **Regression Tests** — Bug 修复包含重现原始 bug 并证明已解决的测试

## 10. Review Process（三遍扫描法）

分三遍工作。不要试图一次抓住所有问题。

| 遍次 | 重点 | 时间 | 寻找什么 |
|------|-------|------|---------|
| First | 高层结构 | 2-5 min | 架构适配、文件组织、API 设计、整体方法 |
| Second | 逐行细节 | Bulk | 逻辑错误、安全问题、性能问题、边界情况 |
| Third | 边界情况与加固 | 5 min | 失败模式、并发、边界值、缺失测试 |

### First Pass (2-5 分钟)

1. 阅读 PR 描述和关联 issue
2. 扫描文件列表 — 变更范围是否合理？
3. 检查整体方法 — 这是问题的正确解决方案吗？
4. 验证变更不会引入架构漂移

### Second Pass (主要审查时间)

1. 从上到下阅读每个文件 diff
2. 对照上方 checklist 检查每个函数变更
3. 验证每个 I/O 边界的错误处理
4. 标记任何让你停顿的内容 — 相信直觉

### Third Pass (5 分钟)

1. 思考生产环境中可能出什么问题
2. 检查你标记的代码路径是否缺少测试
3. 验证回滚安全性 — 此变更能否无损回滚？
4. 如需要确认文档和 changelog 已更新

## 11. Severity Levels（严重级别分类）

按严重级别分类每条评论，让作者知道什么阻断合并。

| Level | Label | Meaning | Blocks Merge? |
|-------|-------|---------|---------------|
| Critical | `[CRITICAL]` | 安全漏洞、数据丢失或生产崩溃 | Yes |
| Major | `[MAJOR]` | Bug、逻辑错误或显著性能回归 | Yes |
| Minor | `[MINOR]` | 可降低未来维护成本的改进建议 | No |
| Nitpick | `[NIT]` | 风格偏好、命名建议或琐碎清理 | No |

**始终在你的评论前加上严重级别标签。这消除了重要性的歧义。**

## 12. Giving Feedback（反馈原则）

### Principles

- **Be specific** — 指向确切行并解释问题，不只是「这是错的」
- **Explain why** — 陈述风险或后果，而不只是规则
- **Suggest a fix** — 尽可能提供具体替代方案或代码片段
- **Ask, don't demand** — 对主观点使用提问：「你觉得...怎么样？」
- **Acknowledge good work** — 称赞干净解决方案、巧妙优化或彻底测试
- **Separate blocking from non-blocking** — 使用严重级别标签让作者知道重点

### Example Comments

**Bad:**
> This is wrong. Fix it.

**Good:**
> `[MAJOR]` This query interpolates user input directly into the SQL string (line 42), which is vulnerable to SQL injection. Consider using a parameterized query:
> ```sql
> SELECT * FROM users WHERE id = $1
> ```

**Bad:**
> Why didn't you add tests?

**Good:**
> `[MINOR]` The new `calculateDiscount()` function has a few branching paths — could we add tests for the zero-quantity and negative-price edge cases to prevent regressions?

**Bad:**
> I would have done this differently.

**Good:**
> `[NIT]` This works well. An alternative approach could be extracting the retry logic into a shared `withRetry()` wrapper — but that's optional and could be a follow-up.

## 13. Review Anti-Patterns（审查反模式）

避免这些常见陷阱，它们浪费时间并损害团队信任：

| Anti-Pattern | Description |
|--------------|-------------|
| **Rubber-Stamping** | 未阅读即批准。制造虚假信心并放过 bug |
| **Bikeshedding** | 花 30 分钟辩论变量名而忽略竞态条件 |
| **Blocking on Style** | 因 linter 应自动强制执行的格式拒绝批准 |
| **Gatekeeping** | 要求你个人偏好方案而提交的正确 |
| **Drive-by Reviews** | 留一条模糊评论后消失。承诺跟进到底 |
| **Scope Creep Reviews** | 请求不相关重构应是单独 PR |
| **Stale Reviews** | 让 PR 停留数天。24 小时内 review 或移交他人 |
| **Emotional Language** | 「这很糟」或「明显错的」。批评代码而非人 |

## 14. NEVER Do（禁止行为）

1. **NEVER approve without reading every changed line** — rubber-stamping 比 no review 更糟
2. **NEVER block a PR solely for style preferences** — 使用 linter；人类审查逻辑
3. **NEVER leave feedback without a severity level** — 歧义导致浪费周期
4. **NEVER request changes without explaining why** — 「fix this」教不了任何东西
5. **NEVER review more than 400 lines in one sitting** — 理解力急剧下降；拆分大型 PR 到多个会话
6. **NEVER skip the security checklist** — 一个漏掉的漏洞抵得上一百个风格 nit
7. **NEVER make it personal** — 审查代码而非编码者；假设善意

## 15. 与 dev-pr-review 组合使用

当执行完整 PR Review 时，建议组合方式：

```
┌──────────────────────────────────────────────┐
│           完整 PR Review 流程                 │
├──────────────────────────────────────────────┤
│                                              │
│  Step 1: dev-pr-review (项目守门员)            │
│    ↓                                         │
│    • 项目红线扫描                             │
│    • 技术栈合规 (<HTTP_LIB>/<UI_LIB>)        │
│    • 残留模式检测                             │
│    • 高风险链路标记                           │
│    • 生成交付物报告                           │
│                                              │
│  Step 2: code-review (质量放大器)             │
│    ↓                                         │
│    • Security Checklist (API/认证变更时)      │
│    • Performance Checklist (查询/渲染变更时)   │
│    • Correctness Checklist (核心逻辑变更时)    │
│    • Maintainability Checklist (重构/新模块)   │
│                                              │
│  Step 3: 合并输出                            │
│    → review-report.md                        │
│    → 含 Summary / Changed Files / Risks /    │
│      Tests / Human Review Focus              │
│                                              │
└──────────────────────────────────────────────┘
```

**适用时机**（见 `.agents/rules/project-rules.md`「编码约束」）：
- `dev-pr-review`：**必做**，确保符合团队规范
- `code-review`：**必做**，所有代码修改 / 新增完成后强制自审（纯文档 / 注释 / 配置文案修改可豁免）；高风险链路或复杂逻辑变更须完整执行五维度 checklist

## 16. 关联

- 命令入口：`dev-code-review`（薄 adapter，提供 `/dev-code-review` 命令 + 触发词路由，见 `.agents/skills/dev-code-review/SKILL.md`）
- 项目守门员：`dev-pr-review` → `.agents/workflows/pr-review.md`
- 强制自审约束：`.agents/rules/project-rules.md`「编码约束」
- DoD 联动：`workflows/development.md` §10/§13、`bugfix.md` §13、`refactor.md` §8、`hooks/validation-checklist.md` Stop 检查
