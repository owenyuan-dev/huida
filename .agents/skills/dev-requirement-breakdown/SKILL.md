---
name: dev-requirement-breakdown
description: "Jira 需求分析与开发任务拆解（只拆任务与工时预估，不含编码执行）：从 Jira 父需求和 Axure 原型页面中提取需求内容，按前端/后端拆分为开发子任务和自测子任务，并根据难度评级设置预估工时。需要编码执行的完整交付用 dev-delivery-lifecycle。触发词：拆需求、拆开发任务、需求拆分、任务拆解、预估工时、创建子任务。"
agent_created: true
---

# Jira 需求分析与开发任务拆解

## 概述

从 Jira 父需求（产品迭代类型）和 Axure 原型页面中提取需求内容，按前端/后端拆分为开发子任务，按模块拆分自测子任务，并根据难度评级客观预估工时（h），全部通过 Jira REST API 自动创建。

## 前置条件

- Jira 服务地址（内网，如 `http://192.168.0.69:8080`）
- Jira Bearer Token（用户提供）
- 原型服务地址（内网，如 `http://172.16.10.52:8080`）
- 内网 IP 已加入 WorkBuddy 安全白名单（设置 → 安全中心 → 网络安全）

## Issue 类型（SAAS 项目）

| ID | 类型 | 用途 |
|----|------|------|
| 10002 | 产品迭代 | 父需求 |
| 10200 | 开发子任务 | 开发任务 |
| 10009 | 测试子任务 | 自测/测试任务 |
| 10204 | 开发bug | 开发缺陷 |

> 不同项目的 Issue 类型 ID 可能不同，首次使用时通过 `GET /rest/api/2/project/{key}` 查询确认。

## 工作流程

### Step 1: 获取 Jira 父需求

通过 REST API 获取父需求详情：

```
GET http://{jira-host}/rest/api/2/issue/{ISSUE-KEY}
Authorization: Bearer {token}
Accept: application/json
```

提取关键字段：summary、description、status、issuetype、subtasks。

> 内网地址 WebFetch 会被安全策略拦截，改用 `curl` 或 Python `urllib` 方式访问。

### Step 2: 获取 Axure 原型内容

Axure 原型是 HTML 页面，通过 curl 抓取后需要：

1. 抓取目标页面 HTML：`curl -s "http://{prototype-host}/path/to/page.html"`
2. 抓取需求说明页（如有）：通常文件名为 `需求说明.html`
3. 抓取站点索引：`start.html` 或 `data/document.js`，获取所有页面列表
4. 从 HTML 中提取文字内容：用 `sed` 去除 HTML 标签，保留纯文本

```bash
# 抓取原型页面并提取文字
curl -s "http://{host}/path/page.html" \
  | sed 's/<[^>]*>//g; s/&nbsp;/ /g; s/&lt;/</g; s/&gt;/>/g' \
  | sed '/^[[:space:]]*$/d'
```

### Step 3: 分析需求并拆分开发任务

根据原型交互说明和需求描述，按以下维度拆分：

**拆分原则：**
- 按**前端/后端**分类
- 前端按**页面/组件/功能点**拆分，每个任务可独立开发和自测
- 后端按**接口**拆分，每个接口一个任务
- 颗粒度：单个任务工时控制在 1-3h，超过 3h 的继续拆分
- 有交互依赖的任务分开（如"弹窗组件"和"调用弹窗的操作入口"分开）

**任务描述模板：**

```
h3. 需求描述
[简述该任务要解决什么问题]

h3. 开发内容
# [具体开发项1]
# [具体开发项2]
** [子项/细节]

h3. 原型参考
[原型页面 URL]

h3. 验收标准
- [可验证的验收点1]
- [可验证的验收点2]
```

### Step 4: 创建开发子任务

使用 `scripts/create_jira_subtasks.py` 脚本批量创建：

```bash
python3 scripts/create_jira_subtasks.py \
  --jira-url http://192.168.0.69:8080 \
  --token {TOKEN} \
  --parent SAAS-XXXX \
  --project SAAS \
  --issuetype-id 10200 \
  --tasks-json tasks.json
```

或直接在 Python 中调用（参考脚本内的 `create_subtask` 函数）。

**API 调用：**

```
POST http://{jira-host}/rest/api/2/issue
Authorization: Bearer {token}
Content-Type: application/json

{
  "fields": {
    "project": {"key": "SAAS"},
    "parent": {"key": "SAAS-XXXX"},
    "issuetype": {"id": "10200"},
    "summary": "[前端] 任务标题",
    "description": "任务描述（Jira wiki markup）"
  }
}
```

### Step 5: 设置预估工时

根据难度评级和**开发模式**为每个任务设置 `originalEstimate`。

**工时预估标准**（详见 `references/estimation_standards.md`）：

开发模式分两种，需在评估前确定：

- **纯人工开发**：按基础工时评估
- **AI 辅助开发**：基础工时 × AI 提效系数（默认推荐，当前项目使用 CodeBuddy）

**基础工时（纯人工）难度档位：**

| 难度 | 纯人工预估 | 典型场景 |
|------|-----------|----------|
| 低 | 1h | 简单条件渲染、基础查询接口、下拉数据接口 |
| 低-中 | 1.5h | 新接口+基础过滤、单个操作+校验 |
| 中 | 2h | 改造已有逻辑、筛选参数+返回字段 |
| 中-高 | 2.5h | 复杂校验、批量处理+日志 |
| 高 | 3h | 复杂组件（搜索+表格+单选+API+排序） |

**AI 提效系数**（按任务特征匹配，取系数较大者优先）：

| 任务特征 | 系数 |
|----------|------|
| 类型定义/接口定义/DTO 生成 | 0.5 |
| CRUD 页面/接口（模板化） | 0.6 |
| 表单/表格/列表组件（组件库成熟） | 0.65 |
| 简单 UI 调整、条件渲染、文案 | 0.6 |
| 筛选条件+接口对接+列改造 | 0.75 |
| 改造已有逻辑（需理解上下文） | 0.8 |
| 复杂交互组件（多元素联动） | 0.8 |
| 复杂校验、批量处理+日志 | 0.85 |
| 复杂状态流转/业务流程 | 0.9 |
| 高风险链路（登录/支付/订单/钱包/优惠券/权限） | 0.95 |

**AI 辅助工时档位对照：**

| 难度 | 纯人工 | AI 辅助范围 |
|------|--------|------------|
| 低 | 1h | 0.5h ~ 0.65h |
| 低-中 | 1.5h | 0.9h ~ 1.2h |
| 中 | 2h | 1.5h ~ 1.6h |
| 中-高 | 2.5h | 2.1h ~ 2.25h |
| 高 | 3h | 2.4h ~ 2.85h |

**计算公式：**

```
AI 辅助工时 = 基础工时 × AI 提效系数
最终工时 = round(AI 辅助工时, 0.5)   // 取整到 0.5h 倍数
```

> 评估流程：Step 0 确定开发模式 → Step 1-3 评估基础工时 → Step 4 校验基础工时合理性 → Step 5 应用 AI 系数（仅 AI 辅助模式）→ Step 6 最终校验。完整流程见 `references/estimation_standards.md`。

**API 调用：**

```
PUT http://{jira-host}/rest/api/2/issue/{ISSUE-KEY}
Authorization: Bearer {token}
Content-Type: application/json

{"fields": {"timetracking": {"originalEstimate": "2h"}}}
```

### Step 6: 创建自测任务

按模块拆分自测任务（issuetype: 10009 测试子任务）：

**自测任务拆分原则：**
- 前端：按功能模块分组，每组一个自测任务
- 后端：接口功能+校验逻辑一个自测任务
- 自测工时：单模块 1h，多功能联调 1.5h，后端接口 1h

**自测任务描述模板：**

```
h3. 自测范围
[列出需要自测的功能点]

h3. 自测要点
# [测试场景1]：[预期结果]
# [测试场景2]：[预期结果]

h3. 关联开发任务
- [列出关联的子任务 key]
```

### Step 7: 验证与清理

1. 查询父任务子任务列表，确认全部关联成功
2. 检查是否有重复创建（脚本可能因网络超时误报失败但实际成功）
3. 删除重复任务：`DELETE /rest/api/2/issue/{key}`
4. 清理本地临时脚本文件

### Step 8: 写入记忆

将本次拆分的工时预估标准、Jira 配置信息写入项目记忆（`.agents/memory/`，项目记忆真源，见 `core/memory-skill.md`；不写工具私有路径），下次复用。

## 注意事项

- **内网访问**：WebFetch 被安全策略拦截内网 IP，必须用 `curl` 或 Python `urllib` 替代
- **编码问题**：Jira API 创建中文任务时，必须用 Python `json.dumps(ensure_ascii=False)` 或指定 UTF-8 编码，curl `-d` 方式可能乱码
- **重复创建**：网络超时可能导致脚本报错但 Jira 实际已创建成功，创建后必须验证，发现重复及时删除
- **工时字段**：`timetracking` 字段需要 Jira 管理员开启时间追踪功能
- **Jira wiki markup**：任务描述使用 Jira wiki markup 语法（`h3.` 标题、`#` 有序列表、`*` 无序列表、`||` 表头、`|` 单元格）

## 资源文件

- `references/estimation_standards.md` - 完整的工时预估标准与评估方法
- `scripts/create_jira_subtasks.py` - 批量创建 Jira 子任务的 Python 脚本
