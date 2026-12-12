---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# MCP Tools Skill

## 1. Skill 目标

本 Skill 统一说明团队标配 MCP 工具的**使用场景、调用规范与红线**，供 `development.md` 等 workflow 在需要时引用。

团队标配 MCP：

| MCP | 用途 | 工具前缀 |
| --- | --- | --- |
| **Pencil** | `.pen` 设计文件读取 / 编辑 / 验收 | `mcp__pencil__*` |
| **Figma** | Figma 设计稿节点 / 样式 / 图切（按需） | `mcp__figma__*` |
| **Context7** | 库 / 框架 / SDK / CLI 权威文档查询 | `mcp__context7__*` |
| **Playwright** | H5 浏览器自动化 / 截图 / 控制台错误 / UI 验收 | `mcp__playwright__*`（官方包）/ `mcp__Playwright__*`（executeautomation 旧版） |
| **Apifox** | 接口文档 / 契约读取 / 字段核对（<API_DOC_SITE>） | `mcp__Apifox__*` |

> 原则：MCP 工具只读 / 只查询优先；外发内容视为公开（可能被缓存或索引）；交互式鉴权 MCP 不进 headless / cron 流程。

### 适用

- 需要读取设计稿（Pencil `.pen` / Figma）→ 还原清单交给 `design-analysis-skill.md`。
- 引入新库 / 不确定 API 时用 Context7 查权威文档。
- H5 浏览器自动化验收（截图、控制台错误、交互）→ 配合 `ui-verification-skill.md`。
- 接口契约字段核对（Apifox）→ 配合 `api-skill.md`。

### 不适用

- 设计稿拆解方法论与产出格式 → `design-analysis-skill.md`
- 样式实现与主题 token → `ui-style-skill.md`
- 接口封装与请求层规范 → `api-skill.md`
- 代码评审与门禁 → `review-skill.md`、`quality-gates-skill.md`

---

## 2. Pencil（`.pen` 设计文件）

### 2.1 适用场景

- 从 `.pen` 设计稿读取布局 / 组件 / 样式，转化为页面 / 组件开发清单。
- 设计变更后对实现做视觉验收。
- 导出设计节点为图片用于对照。

### 2.2 调用流程

```text
1. get_editor_state(include_schema: true)
   获取当前编辑器、用户选区与 .pen 文件 schema。
   schema 是后续所有操作的前提，未持有 schema 前不调用其他工具。
2. batch_get（读）
   按-patterns / -nodeIds / -parentId 批量读取节点。
   - 列设计系统组件：patterns: [{ reusable: true }]
   - 避免一次 readDepth > 3，防上下文溢出。
   - 看结构用 snapshot_layout；看视觉效果才用 get_screenshot（昂贵，少用）。
3. batch_design（写）
   按需修改节点属性；执行前先确认 get_editor_state 中的输入格式。
4. get_variables / set_variables
   读取 / 设置主题变量，用于生成全局 CSS 规则。
5. export_nodes
   导出节点为 PNG/JPEG/WEBP/PDF，用于实现对照。
6. get_screenshot
   仅在完整区块完成后做视觉验收，不在每次 batch_design 后调用。
```

### 2.3 红线

- `.pen` 文件**加密**：禁止对 `.pen` 使用 `Read` / `Grep`，必须走 Pencil MCP。
- 先 `get_editor_state(include_schema: true)` 拿到 schema，再用其他工具。
- `batch_design` 属写操作，按 `development.md` 确认节奏执行（高风险或公共设计变更先确认）。
- 设计取稿后，分析结论交 `design-analysis-skill` 产出 UI 清单，不在本 Skill 重复分析步骤。

---

## 3. Figma（设计稿）

### 3.1 适用场景

- 从 Figma 文件读取设计节点、样式 token、图切资源。
- 补充 Pencil 未覆盖的设计来源。

### 3.2 调用流程

```text
1. 定位文件 / Frame / 节点 key。
2. 读取节点结构与样式（颜色、字号、间距、阴影等 token）。
3. 导出图切资源用于实现对照。
4. 样式 token 反哺 .agents/skills/core/ui-style-skill 的主题变量映射。
```

### 3.3 红线

- Figma MCP 按需安装；未连接时在「待确认问题」标注，不臆测设计。
- Figma 内容外发视为公开，不提交涉密设计。
- 取稿结论同样交 `design-analysis-skill` 统一分析。

---

## 4. Context7（文档查询）

### 4.1 适用场景

以下场景**必须**查 Context7，不凭训练记忆断言：

```text
- 引入新依赖或升级库版本（API 语法 / 配置 / 迁移）
- 不确定的库 API、框架能力、CLI 用法
- <UI_LIB> / <HTTP_LIB> / <CSS_SOLUTION> / <FRAMEWORK> / 腾讯云 IM 等关键库的边界用法
- 版本差异（如 Vue 3.3+ 与旧版、<FRAMEWORK> 不同目标平台能力）
```

### 4.2 调用流程

```text
1. resolve-library-id（libraryName + query）
   解析为 Context7 兼容 ID（/org/project 或 /org/project/version）。
   用户已给 /org/project 格式 ID 时可跳过本步。
2. query-docs（libraryId + query）
   提具体问题，如「<HTTP_LIB> 如何禁用缓存」「<UI_LIB> <NAVBAR> 自定义返回」。
```

### 4.3 约束

- 单个问题查询 ≤ 3 次；仍未解决则列入「待确认问题」并考虑官方源。
- 查询关键词与结论记入 plan 的「技术决策」，便于回溯。
- 不把训练数据当权威；版本敏感 API 必须以 Context7 / 官方文档为准。

---

## 5. Playwright（H5 浏览器自动化）

### 5.1 适用场景

- H5 页面截图、样式验证、交互流程检查、控制台错误排查。
- 实现页 vs 设计稿 / UI 清单的视觉验收（配合 `ui-verification-skill.md`）。

### 5.2 调用流程

```text
1. 启动本地 H5：pnpm dev:saas:h5
2. browser_navigate 打开本地页面
3. browser_snapshot / browser_take_screenshot 取结构或视觉
4. browser_console_messages 读控制台错误
5. 必要时 browser_click / browser_type 做交互验收
```

### 5.3 红线

- **只用于 H5**；微信小程序 / App / 鸿蒙用各自平台工具与真机。
- 只连本地或测试环境，**生产页面只读**。
- 可能读取浏览器登录态，不作团队共享能力。
- AI 不得通过 Playwright 对生产环境做写操作（下单、改配置、发布）。
- 官方包 `@playwright/mcp`（前缀 `mcp__playwright__*`）为主推；executeautomation 旧版（`mcp__Playwright__*`，大写 P）逐步迁移。
- 安装与配置见 `docs/guide/19-mcp-setup-and-usage.md §3`。

---

## 6. Apifox（接口文档读取）

### 6.1 适用场景

- 接口接入联调时读取 Apifox 文档定义，校验请求 / 响应字段、类型、枚举。
- 替代手动翻文档，核对契约（配合 `api-skill.md`）。

### 6.2 调用流程

```text
1. 按 <API_DOC_SITE> 连接团队 Apifox 站点
2. 查询目标接口定义（路径、方法、参数、响应）
3. 与 src/api 实现 + src/typings 类型核对
4. 发现差异列入「待确认问题」
```

### 6.3 红线

- **只读**：读取接口定义，不修改 Apifox 文档。
- 不要求 AI 通过 MCP 做写操作。
- 安装与配置见 `docs/guide/19-mcp-setup-and-usage.md §4`。

---

## 7. 通用红线

```text
1. 只读 / 只查询优先；写操作（batch_design、set_variables）按确认节奏执行。
2. 交互式鉴权 MCP（如 claude.ai 类）不进 headless / cron 流程，可能缺席。
3. 外发到 MCP 的内容视为公开：可能被缓存或索引，即使后续删除。
4. 不通过 MCP 提交密钥 / AppID / 生产地址 / 用户隐私数据。
5. 第三方 MCP 引入前必须人工 Review 工具权限与数据流向。
```

---

## 8. 与 workflow 的集成点

| workflow 阶段 | 用哪个 MCP | 说明 |
| --- | --- | --- |
| `development.md` §6 UI 设计前置 | Pencil / Figma | 取稿 → design-analysis → 清单 |
| `development.md` §5 接口清单 | Apifox | 契约核对 / 字段校验 |
| `development.md` §7 文档查询 | Context7 | 新库 / 不确定 API 核查 |
| `bugfix.md` 定位 | Context7 | 怀疑是库行为时核查版本差异 |
| `refactor.md` 方案 | Context7 | 升级 / 迁移路径核查 |
| `pr-review.md` | Context7 | 复核可疑 API 用法 |
| `ui-verification-skill.md` | Playwright | H5 视觉验收 / 控制台错误 |

---

## 9. Review Checklist

```text
[ ] .pen 文件是否仅通过 Pencil MCP 访问（未用 Read/Grep）
[ ] 写操作前是否 get_editor_state 拿到 schema
[ ] get_screenshot 是否只在区块完成后使用（非每步）
[ ] 引入新库 / 不确定 API 是否经 Context7 核查
[ ] Context7 单问题是否 ≤ 3 次，结论是否记入 plan
[ ] Playwright 是否仅用于 H5 且生产只读
[ ] Apifox 是否仅读取接口定义未做写操作
[ ] 是否避免向 MCP 外发密钥 / 生产数据
```

---

## 10. 禁止事项

```text
1. 禁止对 .pen 文件使用 Read / Grep。
2. 禁止未持 schema 调用 batch_design / batch_get 之外的写工具。
3. 禁止凭训练记忆断言版本敏感 API（必须 Context7 / 官方核查）。
4. 禁止把交互式鉴权 MCP 纳入无人值守流程。
5. 禁止通过 MCP 外发密钥、AppID、生产地址、用户隐私。
```
