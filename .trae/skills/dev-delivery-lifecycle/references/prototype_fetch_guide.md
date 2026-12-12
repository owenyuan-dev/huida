# 内网原型抓取操作手册（playwright-mcp-server）

> **用途**：当原型地址为内网 HTTP 地址（如 `http://172.16.10.52:8080/...`），`web_fetch` 工具会自动将 HTTP 升级为 HTTPS 导致抓取失败，此时**必须**使用 `playwright-mcp-server` MCP 工具通过真实浏览器抓取原型内容。
>
> **适用原型类型**：Axure RP、Figma（需登录）、墨刀、本地 HTML 等

---

## 0. 前置条件

1. 已连接 `playwright-mcp-server` MCP 服务
2. 浏览器可访问内网（同一网络环境）
3. 原型地址可正常打开

---

## 1. 工具调用顺序（强制）

> ⚠️ **重要**：调用 `mcp_call_tool` 之前，**必须**先用 `mcp_get_tool_description` 获取该工具的参数 schema。每个工具的 schema 不同，需单独获取。

```text
Step 0: mcp_get_tool_description（批量获取工具 schema）
        ↓
Step 1: playwright_navigate（导航到原型 URL）
        ↓
Step 2: playwright_get_visible_text（获取顶层文本）
        ↓ 判断是否为 Axure（文本稀疏）
Step 3a: 普通 HTML → 直接使用 Step 2 的文本
Step 3b: Axure/iframe 内容 → playwright_evaluate（提取 iframe 内文本）
        ↓
Step 4: playwright_screenshot（截图存档）
        ↓ 多页面原型
Step 5: playwright_click / playwright_navigate（切换页面，重复 Step 2-4）
```

---

## 2. Step 0：获取工具参数 Schema

**一次性批量获取**所有需要的工具 schema（可在一次 `mcp_get_tool_description` 调用中请求多个）：

```text
mcp_get_tool_description({
  toolRequests: "[['playwright-mcp-server','playwright_navigate'],
                  ['playwright-mcp-server','playwright_get_visible_text'],
                  ['playwright-mcp-server','playwright_get_visible_html'],
                  ['playwright-mcp-server','playwright_evaluate'],
                  ['playwright-mcp-server','playwright_screenshot'],
                  ['playwright-mcp-server','playwright_click']]"
})
```

返回的 schema 包含每个工具的 `inputSchema`，后续 `mcp_call_tool` 的 `arguments` 必须符合该 schema。

---

## 3. Step 1：导航到原型地址

```text
mcp_call_tool({
  serverName: "playwright-mcp-server",
  toolName: "playwright_navigate",
  arguments: {
    "url": "http://172.16.10.52:8080/SAAS/.../page.html",
    "waitUntil": "networkidle",
    "timeout": 30000
  }
})
```

**参数说明**：
- `url`: 原型完整 URL（含 hash 片段，如 `#id=xxx&p=页面名&g=序号`）
- `waitUntil`: `"networkidle"` 确保页面所有资源（JS/CSS/图片）加载完成，Axure 原型必选
- `timeout`: 30000ms（Axure 原型加载较慢，默认值可能不够）

---

## 4. Step 2：获取顶层页面文本

```text
mcp_call_tool({
  serverName: "playwright-mcp-server",
  toolName: "playwright_get_visible_text",
  arguments: {}
})
```

**判断逻辑**：
- 若返回文本**内容丰富**（含字段名、按钮名、业务规则）→ 普通页面，直接使用
- 若返回文本**稀疏**（仅含 "CLOSE"、"页面名"、"(N of M)" 等框架文字）→ **Axure 原型**，进入 Step 3b

---

## 5. Step 3b：提取 Axure iframe 内容（关键步骤）

> Axure 原型将真实内容渲染在 `mainFrame` iframe 内，顶层页面只有站点框架。

### 5.1 定位 iframe

```javascript
// ✅ 正确写法：表达式形式（不能使用 return）
JSON.stringify(Array.from(document.querySelectorAll('iframe')).map(f => ({id: f.id, name: f.name, src: f.src})))
```

> ⚠️ **常见错误**：在 `playwright_evaluate` 的 script 中使用 `return` 会报错 `Illegal return statement`。必须使用**表达式形式**（最后一行作为返回值）。

```text
mcp_call_tool({
  serverName: "playwright-mcp-server",
  toolName: "playwright_evaluate",
  arguments: {
    "script": "JSON.stringify(Array.from(document.querySelectorAll('iframe')).map(f => ({id: f.id, name: f.name, src: f.src})))"
  }
})
```

返回示例：`"[{\"index\":0,\"id\":\"mainFrame\",\"name\":\"mainFrame\",\"src\":\"about:blank\"}]"`

### 5.2 提取 iframe 文本内容

```javascript
// ✅ 提取 mainFrame 的可见文本
const f = document.getElementById('mainFrame');
(f.contentDocument || f.contentWindow.document).body.innerText
```

```text
mcp_call_tool({
  serverName: "playwright-mcp-server",
  toolName: "playwright_evaluate",
  arguments: {
    "script": "const f = document.getElementById('mainFrame'); (f.contentDocument || f.contentWindow.document).body.innerText"
  }
})
```

返回的 `innerText` 包含 Axure 页面所有可见文本（按换行符分隔），如：
```
有门槛
消费满
元
件
观看时长
直播间满足观看条件，可参与抽奖
...
```

### 5.3 提取 iframe HTML 结构（可选，用于精确定位元素）

```text
mcp_call_tool({
  serverName: "playwright-mcp-server",
  toolName: "playwright_get_visible_html",
  arguments: {"cleanHtml": true, "maxLength": 5000}
})
```

### 5.4 通过 evaluate 获取更结构化的内容

若 `innerText` 不够清晰，可用 DOM 查询提取更结构化数据：

```javascript
// 提取所有文本节点，保留层级
JSON.stringify(
  Array.from(document.getElementById('mainFrame')
    .contentDocument.querySelectorAll('p, span, div'))
    .filter(el => el.children.length === 0 && el.innerText.trim())
    .map(el => ({tag: el.tagName, text: el.innerText.trim(), class: el.className}))
)
```

---

## 6. Step 4：截图存档

```text
mcp_call_tool({
  serverName: "playwright-mcp-server",
  toolName: "playwright_screenshot",
  arguments: {
    "name": "原型页面名",
    "fullPage": true,
    "width": 1400,
    "height": 900,
    "savePng": true
  }
})
```

**说明**：
- `fullPage: true` 截取完整页面（含滚动区域）
- `savePng: true` 保存为 PNG 文件到用户 Downloads 目录
- 文件名格式：`{name}-2026-07-25T08-29-12-019Z.png`
- 截图可用于交付报告附件

---

## 7. Step 5：多页面原型遍历

Axure 原型站点地图通常包含多个页面（需求说明、各业务页面、APP端、直播间等）。

### 7.1 通过 URL hash 切换页面（推荐）

Axure URL 的 hash 格式：`#id={pageId}&p={pageName}&g={序号}`

修改 hash 即可切换页面：

```text
mcp_call_tool({
  serverName: "playwright-mcp-server",
  toolName: "playwright_navigate",
  arguments: {
    "url": "http://172.16.10.52:8080/.../#id=需求说明页id&p=需求说明&g=1",
    "waitUntil": "networkidle"
  }
})
```

### 7.2 通过点击站点地图节点切换

Axure 左侧站点树节点可通过 CSS 选择器点击：

```text
mcp_call_tool({
  serverName: "playwright-mcp-server",
  toolName: "playwright_click",
  arguments: {"selector": ".sitemapPageLink[pageName='需求说明']"}
})
```

> 站点树选择器可能因 Axure 版本不同而变化，建议先用 `playwright_get_visible_html` 查看站点树结构。

### 7.3 遍历策略

```text
1. 首次导航后，记录站点地图页面总数（顶层文本含 "(N of M)"）
2. 按顺序遍历每个页面：
   - 修改 URL hash 的 g 参数（序号）从 1 到 M
   - 或点击站点树各节点
3. 每个页面重复 Step 2-4（文本提取 + 截图）
4. 将所有页面内容合并为完整需求文档
```

---

## 8. 完整抓取示例（Axure 原型）

以"福袋抽奖增加现金红包与观看时长限制"原型为例：

```text
# Step 0: 获取工具 schema
mcp_get_tool_description({toolRequests: "[[...6个工具...]]"})

# Step 1: 导航
mcp_call_tool(playwright_navigate, {url: "http://172.16.10.52:8080/SAAS/.../#id=byc6n6&p=抽奖活动&g=1", waitUntil: "networkidle", timeout: 30000})

# Step 2: 获取顶层文本（稀疏 → 判定为 Axure）
mcp_call_tool(playwright_get_visible_text, {})
# 返回: "CLOSE\n抽奖活动\n(2 of 3)\n..." → 文本稀疏

# Step 3b: 提取 iframe
mcp_call_tool(playwright_evaluate, {script: "JSON.stringify(Array.from(document.querySelectorAll('iframe')).map(f=>({id:f.id,name:f.name,src:f.src})))"})
# 返回: "[{\"id\":\"mainFrame\",...}]"

mcp_call_tool(playwright_evaluate, {script: "const f=document.getElementById('mainFrame');(f.contentDocument||f.contentWindow.document).body.innerText"})
# 返回: "有门槛\n消费满\n元\n件\n观看时长\n直播间满足观看条件，可参与抽奖\n...实物奖品\n优惠券\n现金红包\n..."

# Step 4: 截图
mcp_call_tool(playwright_screenshot, {name: "lottery_activity", fullPage: true, savePng: true})

# Step 5: 遍历其他页面（需求说明页 g=1, APP端 g=3 等）
mcp_call_tool(playwright_navigate, {url: "http://172.16.10.52:8080/.../#id=需求说明&p=需求说明&g=1"})
mcp_call_tool(playwright_evaluate, {script: "const f=document.getElementById('mainFrame');(f.contentDocument||f.contentWindow.document).body.innerText"})
# ... 重复
```

---

## 9. 抓取后处理

### 9.1 文本清洗

`innerText` 返回的文本按 `\n` 分隔，需要：
1. 去除空行和重复行
2. 按 Axure 组件分组（标题、表单字段、按钮、说明文字）
3. 还原 UI 层级关系

### 9.2 结构化输出

将清洗后的文本按 SKILL.md 的 1.4 节"需求点总结"模板输出结构化需求点。

### 9.3 截图归档

将截图文件路径记录到交付报告"附件"部分，用于人工复核对照。

---

## 10. 故障排查

| 问题 | 原因 | 解决方案 |
|------|------|---------|
| `web_fetch` 返回 "fetch failed" | HTTP 被强制升级为 HTTPS，内网 IP 无 HTTPS | 改用 playwright-mcp-server |
| `playwright_evaluate` 报 "Illegal return statement" | script 中使用了 `return` | 改为表达式形式，最后一行作为返回值 |
| `playwright_get_visible_text` 返回稀疏文本 | Axure 内容在 iframe 内 | 使用 `playwright_evaluate` 提取 `mainFrame` iframe 内容 |
| iframe `src` 为 `about:blank` | Axure 动态渲染，src 不反映真实地址 | 正常现象，通过 `contentDocument.body.innerText` 仍可获取内容 |
| 导航超时 | Axure 资源加载慢 | 增加 `timeout` 到 60000ms |
| 站点树点击无效 | CSS 选择器不匹配 | 先用 `playwright_get_visible_html` 查看站点树 DOM 结构 |
| 截图无法被 AI 读取 | 模型不支持图片输入 | 截图主要用于人工对照和交付报告附件，AI 依赖文本提取 |

---

## 11. 与其他抓取方式的对比

| 维度 | web_fetch | playwright-mcp-server | Python parse_prototype.py |
|------|-----------|----------------------|--------------------------|
| HTTP 内网地址 | ❌ 强制升级 HTTPS 失败 | ✅ 真实浏览器，支持 HTTP | ✅ 需配置代理或内网访问 |
| HTTPS 公网地址 | ✅ | ✅ | ✅ |
| 需登录的原型 | ❌ 无法处理登录 | ✅ 可模拟登录交互 | ❌ |
| iframe 内容 | ❌ 不解析 iframe | ✅ 通过 evaluate 提取 | ⚠️ 需额外处理 |
| JavaScript 渲染 | ❌ 静态 HTML | ✅ 完整执行 JS | ⚠️ 需 headless 浏览器 |
| 截图能力 | ❌ | ✅ | ❌ |
| 速度 | ⚡ 最快 | 🐢 较慢（浏览器启动） | ⚡ 快 |
| **推荐场景** | 公网静态页面 | **内网原型/需登录/Dynamic** | 批量处理本地 HTML |

**决策原则**：内网 HTTP 地址 → **必选 playwright-mcp-server**
