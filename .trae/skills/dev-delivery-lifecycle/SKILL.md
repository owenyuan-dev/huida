---
name: dev-delivery-lifecycle
description: Jira 需求交付全流程编排（需求→检查→拆分→编码→验证→交付 6 阶段），集成 dev-requirement-breakdown/dev-development/dev-ponytail/dev-code-review/dev-bugfix。触发：需求交付/拆分开发/需求到代码/Jira交付/原型转任务/完整交付。
freedom: medium
---

# Jira 需求交付全流程技能 (Jira Delivery Lifecycle)

> **版本**: 1.6.0
> **依赖技能**: `dev-requirement-breakdown` + `dev-development` + `dev-ponytail` + `dev-code-review` + `dev-bugfix`
> **Jira 操作层**: 查询 / 建单 / 状态流转统一走 **jira-workflow**（MCP 读 + CLI 写，通道与凭据约定见 `.agents/workflows/jira-ops.md`；本技能内的 Jira 操作细节见 [references/jira-ops-integration.md](references/jira-ops-integration.md)）
> **编码哲学**: 🐴 **Ponytail 极简主义**（Phase 4 自动启用）

---

## 目录

- 技能概述 → 完整工作流（6 阶段）→ 详细执行步骤（Phase 1-6）→ 文件结构 → 技能关系 → 快速开始 → 注意事项 → 成功案例 → 版本历史

---

## 📋 技能概述

本技能实现从 **Jira 需求 → 原型分析 → 任务拆分 → 编码实现 → 自测验证 → Code Review → 人工自测 → 交付** 的完整闭环流程。

### 核心价值

| 痛点 | 解决方案 |
|------|---------|
| 原型与需求对不齐 | 原型内容逐项核对检查清单 |
| 任务拆分遗漏 | 标准化拆分模板 + 业务闭环检查 |
| 开发过程无标准 | 强制走 dev-development 工作流 |
| **代码过度设计** | 🐴 **Ponytail 极简主义**（懒惰阶梯 + 项目优先级） |
| 质量无保障 | Code Review + 自测 Checklist 双重保障 |
| 交付标准模糊 | 明确的交付标准文档 |

---

## 🔄 完整工作流（6阶段）

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  Phase 1:       │───▶│  Phase 2:       │───▶│  Phase 3:       │
│  需求获取与分析  │    │  原型检查与      │    │  任务拆分与      │
│                 │    │  业务风险评估     │    │  创建           │
└─────────────────┘    └─────────────────┘    └─────────────────┘
        │                       │                       │
        ▼                       ▼                       ▼
   输入:                    检查:                   输出:
   · Jira地址               · 需求闭环              · 开发子任务列表
   · 原型地址               · 业务风险              · 工时预估
                           · 业务标准              · 自测任务
                                                   · Jira子任务链接
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  Phase 4:       │───▶│  Phase 5:       │───▶│  Phase 6:       │
│  编码实现        │    │  质量验证        │    │  交付准备        │
│                 │    │                 │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
        │                       │                       │
        ▼                       ▼                       ▼
   执行:                   验证:                   产出:
   · dev-development        · 自测Checklist         · 交付报告
   · 按任务编码            · Code Review           · 人工自测指引
   · 单元测试              · Lint/TypeCheck        · 风险说明
```

---

## 📖 详细执行步骤

### Phase 1: 需求获取与分析

#### 1.1 收集输入信息

**必须提供**:
```text
Jira需求地址: https://jira.example.com/browse/SAAS-XXXX
```

**可选信息**（至少提供一个，优先级从高到低）:
```text
原型地址: http://prototype-server.com/page.html     # ⭐ 优先级最高
设计稿链接: https://figma.com/file/xxx              # 可替代原型
后端接口文档: https://swagger.example.com            # 纯接口开发可用
需求截图/描述文档: ./docs/requirement.md             # 最小输入
```

> 🎯 **无原型降级模式**：如果只有 Jira 地址，自动启用"纯需求驱动模式"（详见 Phase 2 附录）

**其他可选信息**:
- 相关需求依赖（前置/后置）
- 优先级和截止日期

#### 1.2 获取 Jira 需求详情

使用 jira-workflow 查询（MCP 优先，通道约定见 `.agents/workflows/jira-ops.md` §1）：
- 需求标题、描述
- 验收标准（Acceptance Criteria）
- 附件（设计图、流程图）
- 关联的 Epic/Story
- 优先级、标签

**调用方式**:
```
# MCP（推荐）：mcp__jira-workflow__issue_info(key="SAAS-XXXX")
# CLI 降级：python -m jira_workflow issue-info SAAS-XXXX
```

#### 1.3 解析原型/需求内容

> 📌 **根据输入自动选择解析模式**，优先使用浏览器抓取内网原型

##### 🌐 方式 A：playwright-mcp-server 浏览器抓取（⭐ 内网原型首选）

**适用场景**：原型地址为内网 HTTP 地址（如 `http://172.16.10.52:8080/...`），`web_fetch` 因强制 HTTPS 升级会失败，**必须使用 `playwright-mcp-server` MCP 工具**通过真实浏览器访问。

> 完整操作手册（6 步标准抓取流程 + Axure iframe 提取要点 + 多页遍历）见 👉 [references/prototype_fetch_guide.md](references/prototype_fetch_guide.md)

**关键要点**：Axure 真实内容在 `mainFrame` iframe 内，须用 `playwright_evaluate` 提取；多页面原型需遍历站点地图全部节点；每页截图存档供交付报告附件。

##### 🐍 方式 B：Python 脚本解析（公网原型或本地 HTML 文件）

**适用场景**：原型为公网 HTTPS 地址或本地导出的 HTML 文件。

```python
# 使用 dev-requirement-breakdown 的解析逻辑
from scripts.parse_prototype import extract_text_content

content = extract_text_content(prototype_url)
# 返回: 页面标题、字段列表、交互描述、业务规则
```

##### 📉 方式 C：无原型（纯 Jira 需求驱动）⬇️ 降级模式

```python
# 从 Jira 需求详情中提取结构化信息
from scripts.parse_jira_requirement import extract_requirement_content

content = extract_requirement_content(jira_url, jira_token)
# 返回: 功能点列表、验收标准、业务规则、技术约束
```

##### 📋 方式选择决策树

```text
原型地址是否为内网 HTTP（172.x / 192.168.x / 10.x）？
├── 是 → 方式 A：playwright-mcp-server 浏览器抓取
│        （web_fetch 会强制升级 HTTPS 导致失败）
└── 否 → 原型地址是否为公网 HTTPS？
         ├── 是 → 方式 B：Python 脚本 / web_fetch
         └── 无原型 → 方式 C：Jira 需求驱动降级模式
```

**原始内容输出格式**:
```markdown
## 需求内容原始提取（来源：{原型/Jira/文档}，方式：{A/B/C}）

### 页面/模块1: [名称]
- **功能点**: 描述
- **输入字段**: 字段名 | 类型 | 必填 | 校验规则
- **操作按钮**: 按钮名 | 触发动作 | 目标页面
- **业务规则**: 规则描述

### 页面2: ...
```

---

#### 1.4 需求点总结（必做，Phase 1 产出物）

> ⚠️ **强制步骤**：原型/Jira 内容解析完成后，**必须**输出结构化的"需求点总结"，作为 Phase 2 检查和 Phase 3 任务拆分的输入。

**总结要求**：
1. 将原始提取内容按**业务模块/功能维度**归类
2. 每个需求点必须可独立测试、可独立拆分任务
3. 区分"新增功能"与"改造现有功能"
4. 标注每个需求点的优先级（P0 核心 / P1 重要 / P2 可选）
5. 识别需求点之间的依赖关系

**需求点总结模板**: 👉 [references/requirement_summary_template.md](references/requirement_summary_template.md)（八维度：新增功能 / 改造现有 / 枚举状态变更 / 数据结构变更 / 业务规则 / 待确认问题 / 依赖关系图 / 初步影响文件清单）

**总结质量检查**：
- [ ] 每个需求点可独立测试？
- [ ] 新增 vs 改造已明确区分？
- [ ] 枚举/状态变更已识别？
- [ ] 数据结构变更已识别？
- [ ] 依赖关系已标注？
- [ ] 待确认问题已记录？
- [ ] 初步影响文件清单已列出？

---

### Phase 2: 需求检查与业务风险评估 ⭐核心差异化

这是本技能相比 `dev-requirement-breakdown` 的**核心增强**。

> 📌 **双模式支持**：
> - **模式 A（有原型）**：执行完整的原型闭环检查（2.1）
> - **模式 B（无原型）**：执行需求完整性检查（见 **附录 2.A 无原型降级模式**）

#### 2.1 需求闭环检查（Checklist）- 有原型时使用

使用 `references/requirement_checklist.md` 进行逐项检查：

| 检查维度 | 检查项 | 通过/失败 | 备注 |
|---------|--------|----------|------|
| **功能完整性** | 所有页面是否覆盖？ | ☐ | |
| | 所有按钮是否有对应动作？ | ☐ | |
| | 表单提交后的跳转是否明确？ | ☐ | |
| | 列表页的分页/筛选/排序是否定义？ | ☐ | |
| **数据完整性** | 所有字段的类型/长度/必填是否标注？ | ☐ | |
| | 枚举值选项是否完整？ | ☐ | |
| | 默认值是否合理？ | ☐ | |
| | 关联数据来源是否明确？ | ☐ | |
| **异常处理** | 空状态展示是否设计？ | ☐ | |
| | 错误提示文案是否统一？ | ☐ | |
| | 网络异常处理？ | ☐ | |
| | 权限不足提示？ | ☐ | |
| **交互细节** | 加载状态（Loading）？ | ☐ | |
| | 操作确认弹窗（删除等危险操作）？ | ☐ | |
| | 下拉刷新/上拉加载？ | ☐ | |
| | 返回逻辑（数据保存提醒）？ | ☐ | |

#### 2.2 业务风险评估

使用 `references/business_risk_assessment.md` 进行评估：

**常见风险类型**:

| 风险类别 | 典型场景 | 影响等级 | 应对措施 |
|---------|---------|---------|---------|
| **数据安全** | 敏感信息明文展示 | 🔴 High | 脱敏处理 |
| **并发问题** | 多人同时操作同一资源 | 🟠 Medium | 乐观锁/悲观锁 |
| **性能瓶颈** | 大列表无虚拟滚动 | 🟠 Medium | 分页/虚拟滚动 |
| **兼容性** | 小程序特有API未做条件编译 | 🟠 Medium | #ifdef 处理 |
| **权限越权** | 未校验操作权限 | 🔴 High | 前端+后端双重校验 |
| **边界条件** | 数值溢出/除零/空指针 | 🟡 Low | 边界测试 |

#### 2.3 业务标准合规性检查

对照项目既有规范：
- ✅ UI 组件库优先级（uview-plus）
- ✅ API 层规范（Alova + src/api）
- ✅ 类型定义规范（src/typings）
- ✅ 状态管理规范（src/store）
- ✅ ID 类型规范（string，禁止 number）
- ✅ 颜色 Token 规范（禁止硬编码）

---

#### 📋 附录 2.A：无原型降级模式（纯 Jira 需求驱动）

> **触发条件**：仅提供 Jira 地址，无原型/设计稿/文档时自动启用。模式对比、需求完整性检查清单（替代 2.1 原型闭环检查）、特殊处理（模糊点待确认列表 / 假设记录 / Phase 5 重点评审）、功能点级拆分示例：👉 [references/requirement_checklist.md](references/requirement_checklist.md)「附录 2.A」。

---

### Phase 3: 任务拆分与创建

#### 3.1 任务拆分策略

**按模块拆分原则**:

```
父需求 SAAS-XXXX: [需求标题]
├── 前端任务
│   ├── SAAS-XXXX-01: 页面A开发（UI + 交互）
│   ├── SAAS-XXXX-02: 页面B开发（UI + 交互）
│   ├── SAAS-XXXX-03: API对接（接口调用 + 数据处理）
│   └── SAAS-XXXX-04: 状态管理（Store/Hook）
├── 后端任务（如需）
│   ├── SAAS-XXXX-05: 接口A实现
│   └── SAAS-XXXX-06: 接口B实现
└── 自测任务
    ├── SAAS-XXXX-07: 功能自测（前端）
    └── SAAS-XXXX-08: 联调自测（前后端）
```

**工时预估标准**（单一来源，不在此双写数值）：👉 [`../dev-requirement-breakdown/references/estimation_standards.md`](../dev-requirement-breakdown/references/estimation_standards.md)（难度评级 × AI 系数，条目级 0.5~8h，含自测子任务预估）

#### 3.2 创建 Jira 子任务（双通道二选一，不重复建单）

> 边界（详见 `jira-ops.md` §4）：拆分方法论归本技能，建单执行优先 jira-workflow；两条通道产物结构一致，**任选其一，禁止混用重复建单**。

**通道 A（默认）：jira-workflow `create`**（单条/少量任务，自带 0.5~8h 校验、必填预估、自测子任务类型）：

```bash
python -m jira_workflow create --project SAAS --parent SAAS-XXXX \
  --summary "【前端】页面A开发（UI + 交互）" --estimate 2h
python -m jira_workflow create --project SAAS --parent SAAS-XXXX \
  --type 测试子任务 --summary "【前端】功能自测" --estimate 1h
```

**通道 B（存量兼容，批量场景）**：`scripts/create_delivery_tasks.py` 从 JSON 批量建单（走 `env/.jira.local` 旧凭据栈，详见 [references/jira-ops-integration.md](references/jira-ops-integration.md)）：

```bash
python .agents/skills/dev-delivery-lifecycle/scripts/create_delivery_tasks.py \
  --parent SAAS-XXXX \
  --tasks local/SAAS-XXXX_tasks.json \
  --token $JIRA_TOKEN \
  --base-url $JIRA_BASE_URL
```

> 📁 **文件输出约定**：任务配置 JSON（`local/SAAS-XXXX_tasks.json`）和交付报告（`local/delivery_report_SAAS-XXXX_YYYYMMDD_HHMMSS.md`）统一输出到项目根目录的 `local/` 目录，该目录已在 `.gitignore` 中配置（`/local/`），不会被 Git 提交。如项目中尚未创建该目录，脚本会自动创建。

**输出**: 子任务链接列表
```markdown
## 已创建的开发任务

| 任务Key | 任务名称 | 预估工时 | 负责人 | 链接 |
|---------|---------|---------|--------|------|
| SAAS-XXXX-01 | 订单列表页开发 | 2h | @dev1 | [查看](link) |
| SAAS-XXXX-02 | 订单详情页开发 | 2.5h | @dev2 | [查看](link) |
| ... | ... | ... | ... | ... |
```

---

### Phase 4: 编码实现（🐴 Ponytail 模式） ⭐集成 dev-development + Git分支隔离

> **核心原则**: 每个Jira子任务**独立分支开发**，所有Commit**必须关联任务编号**

---

#### ⛔ 编码前置门禁：子任务校验（Phase 4 入口必检）

> **强制约束**：编码前**必须**确认 Jira 父需求下已创建对应的子任务。
> **无子任务 → 禁止编码**；**Commit Message 无子任务编号 → 禁止提交**。

**校验步骤**（统一走 jira-workflow，通道约定见 `.agents/workflows/jira-ops.md` §1）：

```bash
# 方式 1（推荐）：MCP —— mcp__jira-workflow__issue_info(key="SAAS-XXXX")，查看 fields.subtasks
# 方式 2（降级）：CLI —— python -m jira_workflow issue-info SAAS-XXXX
```

> 无子任务时输出「⛔ 请先执行 Phase 3 创建子任务后再编码」；已有子任务时列出 key + summary 供记录。
> 旧版裸 `curl` + `env/.jira.local` 凭据校验已废弃（PowerShell 降级写法等细节见 [references/jira-ops-integration.md](references/jira-ops-integration.md)）。

| 条件 | 动作 |
|------|------|
| ⛔ 父需求下**无子任务** | **禁止编码**，返回 Phase 3 先创建子任务 |
| ⛔ Commit Message **无子任务编号** | **禁止提交**，按模板重写 |
| ✅ 子任务已创建 | 记录编号，进入 Git 分支策略；Commit Message 必须关联 |

**Commit Message 模板**：👉 [references/commit_message_template.md](references/commit_message_template.md)

> 模板要点：`{子任务编号} {type}({scope}): {描述}`（任务号前置）+ `关联父需求: {父编号}` + `子任务: {编号列表}`

---

#### 4.0 Git 分支策略（必读）

**⚠️ 重要**: 在开始编码前，**必须**先阅读并遵循 Git 工作流规范：
👉 [references/git_workflow.md](references/git_workflow.md)

**快速开始**:

```bash
# ✅ Step 1: 从对应迭代分支创建功能分支
git checkout sprint/v1.2
git pull origin sprint/v1.2
git checkout -b feature/v1.2/SAAS-XXXX-NN-task-short-name

# 示例: 为子任务 SAAS-4902-01 创建分支
git checkout -b feature/v1.2/SAAS-4902-01-order-list
```

**分支命名规范**: `feature/vx.y/{父需求编号}-{子任务序号}-{简短描述}`

| 子任务 | 分支名 | 说明 |
|--------|--------|------|
| SAAS-4902-01 | `feature/v1.2/SAAS-4902-01-order-list` | 订单列表页 |
| SAAS-4902-02 | `feature/v1.2/SAAS-4902-02-order-detail` | 订单详情页 |
| SAAS-4902-03 | `feature/v1.2/SAAS-4902-03-api-integration` | API对接 |

#### 4.1 Commit Message 规范（强制关联子任务）

> 📋 **完整模板规范**：[references/commit_message_template.md](references/commit_message_template.md)
>
> **强制要求**：每次 Commit **必须**包含 Jira 子任务编号（`SAAS-XXXX`），无编号视为不合规。

所有提交**必须**包含 Jira 任务编号，使用标准化提交助手自动生成：

```bash
# ✅ 推荐方式：使用提交助手（交互式）
pnpm commit:helper --task SAAS-4902-01

# ✅ 命令行模式
pnpm commit:helper \
  --task SAAS-4902-01 \
  --type feat \
  --scope order \
  "实现订单列表页UI和分页加载"
```

**生成的标准格式**（任务号前置，对齐 husky）:
```
SAAS-4902-01 feat(order): 实现订单列表页UI和分页加载

关联父需求: SAAS-4902
子任务: SAAS-4902-01
```

**提交助手会自动**：
1. 生成符合规范的 Commit Message（带 Jira 编号 + Jira 链接）
2. 提交后通过 `commit-tracker.mjs` **扫描 Git log** 统计执行情况

> **完整规范详见**: [references/git_workflow.md#commit-message-格式](references/git_workflow.md)

#### 4.2 准备工作

对每个开发子任务，执行以下准备工作：

```bash
# 1. 从迭代分支创建特性分支
git checkout sprint/v1.2 && git pull origin sprint/v1.2
git checkout -b feature/v1.2/SAAS-XXXX-task-name

# 2. 读取项目规则和工作流
# （自动加载 dev-development skill）
```

#### 4.3 按任务编码（🐴 Ponytail 极简模式自动启用）

> **🔥 核心原则：用最少的代码解决问题，拒绝过度设计**
>
> **Phase 4 自动启用 Ponytail 模式**，所有编码必须通过"懒惰阶梯"检查。

##### 🪜 Ponytail 懒惰阶梯（编码前必跑）

在写任何代码之前，**必须按顺序执行以下阶梯，第一级能解决就停下**：

```
1. 这功能真的需要存在吗？ → YAGNI，跳过（说明原因）
2. 代码库已有类似实现？ → 复用，不重写
3. 标准库/平台 API 能做？ → 用原生
4. 已安装依赖能覆盖？ → 不引入新依赖
5. 能一行搞定？ → 一行，不封装函数/类
6. 以上都不行 → 写最少能工作的代码
```

##### 🎯 本项目技术栈优先级（强制遵守）

| 优先级 | 选择 | 禁止 |
|--------|------|------|
| **P0** | uview-plus 组件 | 自定义组件 / 其他 UI 库 |
| **P1** | Alova (`src/http`) | 新增 HTTP 库 / `uni.request` |
| **P2** | Vue 3 Composition API | Vuex / Pinia（简单场景） |
| **P3** | TypeScript 原生类型 | 运行时类型检查库 |
| **P4** | CSS / UnoCSS | CSS-in-JS / JS 操作样式 |
| **P5** | uni-API | polyfill / 原生插件 |

##### 🚫 项目约束（红线）

- ✅ 使用 `src/store/`、`src/hooks/`、`src/typings/`
- ❌ 禁止新增 `src/composables/`、`src/stores/`
- ❌ 禁止硬编码颜色（使用 Token）
- ❌ 禁止未请求的抽象（单实现的接口、工厂、配置类）

##### 📝 编码流程（融合 dev-development + Ponytail）

**强制遵循** `dev-development` 工作流，每步注入 Ponytail 思维：

1. **需求理解**：确认任务范围与验收标准；🐴 质问——这功能真的需要吗？现有功能能否替代？
2. **制定计划**：拟改文件越少越好，选最简方案；🐴 检查——有无可删的步骤？
3. **执行编码**：先跑懒惰阶梯 → 按技术栈优先级 P0→P5 → Alova / uview-plus / 类型入 `src/typings/`；🐴 原则——一行能解决的不写两行
4. **本地验证**：`pnpm lint` + `pnpm type-check` + 本地功能测试

##### 💡 Ponytail 代码示例（本项目）

```typescript
// ❌ 过度设计：自定义 Service 封装
class OrderService {
  private api: AlovaInstance;
  constructor() { this.api = createAlova({ baseURL: config.apiBaseUrl, ... }); }
  async getOrder(id: string) { return this.api.Get('/order/' + id); }
}

// ✅ Ponytail：直接复用现有 Alova 实例（一行搞定）
import { alovaInstance } from '@/http/alova';
const getOrder = (id: string) => alovaInstance.Get(`/order/${id}`);
```

> 同类对照：列表渲染直接用 `up-list` 等 uview-plus 组件而非抽象通用列表组件；简单场景用 `ref + 函数` 而非为单个页面建 Store。完整哲学见 `dev-ponytail`。

##### 🔍 编码规范强制检查（含 Ponytail 维度）

**基础规范**:
- [ ] API 定义在 `src/api/`
- [ ] HTTP 请求通过 Alova (`src/http/`)
- [ ] 状态管理在 `src/store/`
- [ ] Hooks 在 `src/hooks/`
- [ ] 类型在 `src/typings/`
- [ ] 无 VAF 残留（composables/stores/request.ts）
- [ ] ID 字段使用 string 类型
- [ ] 颜色使用 Token（禁止硬编码）

**🐴 Ponytail 检查**:
- [ ] 是否通过了懒惰阶梯？（没有更简单的实现方式？）
- [ ] 是否复用了现有代码而非重写？
- [ ] 是否使用了项目已有依赖而非引入新库？
- [ ] 是否避免了未请求的抽象（接口/工厂/配置类）？
- [ ] 代码行数是否最小化？（无冗余逻辑）

---

### Phase 5: 质量验证 ⭐集成 dev-code-review

#### 5.1 自测 Checklist

使用 `references/self_test_checklist.md`（7 维度）逐项自测，覆盖：**功能**（主流程/异常流程/边界值/数据展示）、**兼容性**（H5/微信小程序/App）、**性能**（首屏 <3s / 列表 60fps / 无内存泄漏）、**安全性**（无敏感信息泄露 / XSS 防护 / 权限校验）。

#### 5.2 自动化质量检查

```bash
# ESLint 检查
pnpm lint

# TypeScript 类型检查
pnpm type-check

# 构建验证（各平台）
pnpm build:mp-weixin
pnpm build:h5
pnpm build:app
```

#### 5.3 Code Review（dev-code-review）

**触发方式**:
```text
请使用 dev-code-review 对当前分支进行代码审查
```

**审查维度**:
- Security（安全性）
- Performance（性能）
- Correctness（正确性）
- Maintainability（可维护性）
- **🐴 Ponytail（过度设计检查）** ← 新增

**🐴 Ponytail 审查要点**:
- 是否存在未请求的抽象？（单实现的接口/工厂/配置类）
- 是否引入了不必要的依赖？
- 是否有可以删除的"为以后准备的代码"？
- 代码行数是否最小化？
- 是否复用了现有代码而非重写？

**审查产出**:
- 问题清单（CRITICAL/MAJOR/MINOR/NIT）
- 修复建议
- Platform Risks 标记
- Human Review Focus（需人工复核项）

#### 5.4 Bug 修复循环

如果 Code Review 发现问题：
```text
请使用 dev-bugfix 修复以下问题：[问题描述]
```

修复后重新走 5.1 → 5.2 → 5.3 流程，直到通过。

---

### Phase 6: 交付准备

#### 6.1 生成交付报告

> 📁 交付报告输出到 `local/delivery_report_SAAS-XXXX_YYYYMMDD_HHMMSS.md`（Git 忽略目录），`create_delivery_tasks.py` 脚本会自动生成；也可手动创建。
>
> **报告模板**（基本信息 / 任务完成情况 / 质量指标 / 变更文件清单（高风险标记）/ 已知风险 / 人工自测指引 P0-P2 / 附件）：👉 [references/delivery_standards.md](references/delivery_standards.md)「交付报告模板」节。

#### 6.2 交付标准确认

**必须满足的条件**（任一不满足则不能交付）:

- [ ] 所有开发子任务状态为 **Done** 或 **Closed**
- [ ] 自测 Checklist 全部通过
- [ ] Code Review 无 **CRITICAL** 级别问题
- [ ] **MAJOR** 级别问题 < 5 个（且有合理解释或后续修复计划，仅自检参考）
- [ ] `pnpm lint` 和 `pnpm type-check` 通过
- [ ] 高风险链路已标记 **Human Review Focus**
- [ ] 交付报告已完成
- [ ] 人工自测指引已提供

#### 6.2.1 提测流转（交付 → 提测四步链，红线顺序不可颠倒）

> **判定权移交**：本技能不自行判定提测准入——**以 `/dev-pre-test-check` gate 结论为准**（上述 MAJOR<5 等本地指标仅作自检参考）；6.2.1 链路详见 `.agents/workflows/jira-ops.md` §3.1 与 `frontend-delivery-flow.md` §2④。

1. `/dev-pre-test-check` 判 **Go**（Hold / No-Go 禁止提测，回炉 Phase 5 修复后重判）
2. `git-test-reset`（reset test 分支部署，`--force-with-lease`）
3. `/dev-jira-submit-test`：`selftest-report --run-checks` 自测报告 → `submit-test --dry-run` 预演 → 正式流转（自测子任务关单 + Checklist 评论 + 主任务转「提测」+ 群通知文案）

#### 6.3 Git 提交与合并（标准化流程）

> **完整流程详见**: [references/git_workflow.md](references/git_workflow.md)（分支模型 / Commit / MR 模板 / 合并策略）与 [references/git_workflow_cheatsheet.md](references/git_workflow_cheatsheet.md)（日常快速参考）。此处仅列关键链路：

```text
1. 提交：pnpm commit:helper --task SAAS-XXXX-NN（自动生成任务号前置的 Commit Message）
2. 追踪：pnpm commit:tracker scan --count 100（Git log 合规性统计：合规率/开发者排名/不合规清单）
3. 推送：git push -u origin feature/vx.y/SAAS-XXXX-NN-task-name
4. MR：标题 [{父需求编号}] {子任务名称} ({TASK_KEY})；描述含 Jira 链接/变更清单/质量结果/自测报告/CR 结果/高风险标记（模板见 git_workflow.md）
5. 审查合并：Reviewer 确认（Jira 编号齐全/无 VAF 残留/技术栈合规/高风险已标记）→ Squash and Merge 到 sprint/*
6. 清理：切回迭代分支 → 删除已合并功能分支 → 更新 Jira 子任务状态 Done/Closed
```

**多任务并行**：不同子任务尽量修改不同文件，经常同步迭代分支最新代码，有依赖关系的任务按顺序开发。

---

## 📂 文件结构

```
dev-delivery-lifecycle/
├── SKILL.md                              # 本文件 - 技能主文档
├── references/
│   ├── jira-ops-integration.md           # ⭐ Jira 操作细节（jira-workflow 通道/建单双轨/门禁校验/降级）
│   ├── requirement_checklist.md          # 需求闭环检查清单
│   ├── requirement_summary_template.md   # 需求点总结模板（Phase 1.4 产出物）
│   ├── business_risk_assessment.md       # 业务风险评估指南（6大类）
│   ├── delivery_standards.md             # 交付标准 + 交付报告模板
│   ├── self_test_checklist.md            # 自测 Checklist（7维度）
│   ├── git_workflow.md                   # Git工作流规范（分支/Commit/MR）
│   ├── git_workflow_cheatsheet.md        # Git快速参考卡（日常使用）
│   ├── commit_message_template.md        # Commit Message 模板规范（强制关联子任务）
│   └── prototype_fetch_guide.md          # ⭐ 内网原型抓取手册（playwright-mcp-server）
└── scripts/
    ├── create_delivery_tasks.py          # 批量创建Jira子任务脚本（存量通道B）
    ├── generate_delivery_report.py       # 交付报告生成器
    ├── check_jira_meta.py / jira_config.py # Jira 项目元数据查询与凭据配置（旧通道辅助）
    ├── parse_prototype.py                # Axure原型解析脚本
    ├── commit-helper.mjs                 # 🔥 标准化提交助手（自动生成带Jira编号的Commit Message）
    └── commit-tracker.mjs                # 🔥 Git提交记录扫描工具（基于git log统计合规性）
```

> 📁 **生成文件输出目录**：本技能生成的文件（任务配置 JSON、交付报告）统一输出到项目根目录 `local/` 目录，该目录在 `.gitignore` 中配置（`/local/`），不提交到 Git。首次使用时需确保 `.gitignore` 包含 `/local/` 规则。

---

## 🔗 与其他技能的关系

````
                    ┌─────────────────────────────┐
                    │  dev-delivery-lifecycle     │
                    │  (本技能 - 总调度)            │
                    └──────┬──────────┬───────────┘
                           │          │
              ┌────────────▼──┐  ┌────▼────────────┐
              │dev-requirement-│  │  dev-development │
              │ breakdown     │  │ + 🐴 dev-ponytail│
              │ (Phase 1-3)   │  │  (Phase 4)      │
              └───────────────┘  └────┬────────────┘
                                      │
                         ┌────────────▼────────────┐
                         │  dev-code-review          │
                         │  + 🐴 过度设计检查        │
                         │  (质量验证 - Phase 5)    │
                         └────────────┬────────────┘
                                      │
                         ┌────────────▼────────────┐
                         │  dev-bugfix               │
                         │  (Bug修复循环)            │
                         └─────────────────────────┘
````

**调用关系**:
- **Phase 1-3**: 调用 `dev-requirement-breakdown` 的需求获取和任务拆分能力
- **Phase 4**: 调用 `dev-development` 的编码工作流 **+ 自动启用 `dev-ponytail` 极简模式**
- **Phase 5**: 调用 `dev-code-review` 的代码审查能力 **+ Ponytail 过度设计检查**
- **Bug修复**: 调用 `dev-bugfix` 的修复工作流

---

## 🚀 快速开始

```text
# 有原型（最常用）
请使用 dev-delivery-lifecycle 完成需求交付：
Jira地址: https://jira.example.com/browse/SAAS-4902
原型地址: http://172.16.10.52:8080/xxx.html

# 无原型（自动启用降级模式，功能点级拆分）
请使用 dev-delivery-lifecycle 完成需求交付（无原型模式）：
Jira地址: https://jira.example.com/browse/SAAS-5001

# 可选附加输入：设计稿（figma）/ 接口文档（swagger）/ 优先级 / 截止日期 / 仅执行特定阶段（如 Phase 1-3、Phase 5）
```

---

## ⚠️ 注意事项

### 前置条件

1. **Jira 服务可用**: 确保 Jira REST API 可访问
2. **网络环境**: 原型服务需要在内网白名单中
3. **权限配置**: 需要 Jira 的 Create Issue 权限
4. **jira-workflow 已配置**（主通道）: 凭据放 `~/.jira-workflow/`（配置见工具仓库 `docs/team-setup.md`）；批量脚本存量通道走 `env/.jira.local`
5. **playwright-mcp-server 已连接**（内网原型抓取必需）: 当原型为内网 HTTP 地址时，依赖此 MCP 服务通过真实浏览器抓取内容（详见 [references/prototype_fetch_guide.md](references/prototype_fetch_guide.md)）

### 高风险操作警告

以下操作需要特别谨慎（High Risk）:

- [x] **支付相关**: 支付页面/支付回调/退款流程
- [x] **金融操作**: 提现/转账/钱包操作
- [x] **权限管理**: 角色/菜单/权限配置
- [x] **全局请求**: alova.ts / interceptor.ts 修改
- [x] **多项目配置**: config/projects/* 修改
- [x] **生成文件**: 自动生成的类型/路由/页面配置

以上操作必须：
1. 标记为 **High Risk**
2. 在交付报告中突出显示
3. 要求 **人工复核**

### 常见问题

**Q: 没有原型/设计稿怎么办？** ⭐ 常见场景
A: 自动启用 **无原型降级模式**（见附录 2.A）：
   - 从 Jira 需求描述中提取功能点
   - 使用需求完整性检查清单替代原型闭环检查
   - 生成【待确认问题列表】记录模糊点
   - 在交付报告中标注 "无原型交付 - 纯需求驱动"
   - 适用：接口开发/逻辑优化/后端需求/小改动

**Q: 原型无法访问怎么办？**
A: 根据原型地址类型选择抓取方式：
   - **内网 HTTP 地址**（172.x/192.168.x/10.x）：`web_fetch` 会强制升级 HTTPS 失败，**必用 `playwright-mcp-server`**（方式A）→ [prototype_fetch_guide.md](references/prototype_fetch_guide.md)
   - **公网 HTTPS 地址**：直接用 `web_fetch` 或 Python 脚本（方式B）
   - **需登录的原型**：用 `playwright-mcp-server` 模拟登录交互
   - **完全无法访问**：使用截图或导出的 HTML 文件作为替代输入

**Q: 没有 Jira 权限怎么办？**
A: 可以仅生成任务拆分文档（JSON/Markdown），手动在 Jira 创建。

**Q: 需求变更怎么办？**
A: 记录变更点，重新执行 Phase 2（需求检查），更新任务拆分。

**Q: Code Review 不通过怎么办？**
A: 进入 Bug 修复循环（调用 dev-bugfix），修复后重新审查。

---

## 📊 成功案例参考

**SAAS-4902 订单分配归属门店优化**（输入：Jira + 内网原型）：

- Phase 1-2：提取 12 个功能点，发现 2 个需求闭环问题（缺取消分配确认、缺空状态处理）
- Phase 3：拆分 9 开发任务 + 3 自测任务，共 19.5h
- Phase 4：dev-development + 🐴 Ponytail 完成——懒惰阶梯剔除 3 个过度设计（自定义 Store/通用组件/配置类），复用现有 Alova 实例，**代码量比预估减少 23%**
- Phase 5：CR 发现 3 MAJOR + 1 过度设计警告，全部修复
- Phase 6：0 CRITICAL / 2 MAJOR（已记录优化计划），人工自测 15/15 通过，按时交付 ✅

---

## 🔄 版本历史

| 版本 | 日期 | 变更内容 | 作者 |
|------|------|---------|------|
| 1.0.0 | 2026-07-25 | 初始版本，整合需求分析+开发+审查+交付全流程 | AI Assistant |
| **1.1.0** | **2026-07-25** | **🐴 融合 Ponytail 极简主义：Phase 4 自动启用、懒惰阶梯、项目优先级、过度设计检查** | **AI Assistant** |
| **1.2.0** | **2026-07-25** | **📋 新增无原型降级模式：纯 Jira 需求驱动、需求完整性检查清单、待确认问题模板、功能点级任务拆分** | **AI Assistant** |
| **1.3.0** | **2026-07-25** | **⛔ Phase 4 新增编码前置门禁：子任务校验（无子任务禁止编码）+ Commit Message 模板规范（强制关联子任务编号）** | **AI Assistant** |
| **1.4.0** | **2026-07-25** | **🌐 Phase 1 新增 playwright-mcp-server 内网原型抓取方法（方式A）+ 1.4 需求点总结强制步骤（8 维度结构化输出）+ references/prototype_fetch_guide.md 操作手册** | **AI Assistant** |
| **1.5.0** | **2026-07-25** | **📁 生成文件统一输出到 local/ 目录（Git 忽略）：Phase 3.2 脚本命令路径更新 + Phase 6.1 报告输出路径说明 + create_delivery_tasks.py 默认输出改 local/ + 文件结构约定** | **AI Assistant** |
| **1.6.0** | **2026-08-15** | **🔗 与 jira-ops 双轨收敛：Jira 查询/建单统一走 jira-workflow（废弃裸 curl + env/.jira.local 主路径）；Phase 3.2 建单双通道二选一互斥；工时标准单一来源化；Phase 6 新增 6.2.1 提测四步链（判定权移交 /dev-pre-test-check gate）；模板下沉 references/ + Git 节压缩瘦身** | **AI Assistant** |

---

## 📝 许可证

本项目技能文件遵循项目开源协议。
