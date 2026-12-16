# Shadow DOM 内嵌挂件与 `huida-cli` 灌库指南

## 1. 一行 `<script>` 嵌入企业 OA / ERP（Shadow DOM 样式隔离）

Web 管理台内置了单文件原生挂件 `web/public/widget/huida-widget.js`（Shadow DOM 隔离 + HTML 转义 + SSE 流式）；Vue 工程化版本位于 `packages/widget/`，构建产物为 `dist/huida-widget.umd.js`：

```html
<script src="/widget/huida-widget.js"></script>
<script>
  window.HuidaWidget.mount('#kb-box', {     // 也可省略挂载点自动悬浮到 body
    apiBase: '/rag-api/api/v1',              // 网关场景示例：/gateway-api/api/gateway
    bearerToken: 'your-intranet-jwt',        // 仅通过内存 JS 属性传递，不写入 DOM Attribute
    title: 'Huida 企业知识库助手',
    theme: 'light',                          // 支持 light | dark | auto
    kbIds: [1, 2]
  });
</script>
```

本地构建：

```bash
pnpm --dir packages/widget install
pnpm --dir packages/widget build
```

## 2. `huida-cli` 内网批量灌库工具

`@huida/cli` 基于 Node.js 20+ 原生 `fetch` / `FormData` / `openAsBlob`，支持按知识库与文档密级批量扫描上传 `.pdf` / `.docx` / `.xlsx` / `.md` / `.txt`：

```bash
# 构建 CLI
pnpm --dir packages/cli install
pnpm --dir packages/cli build

# 1. 初始化端点（配置文件权限自动设为 0600，亦支持 HUIDA_ADMIN_API_KEY 环境变量）
node packages/cli/dist/bin/cli.js init

# 2. 按部门知识库与密级批量入库
node packages/cli/dist/bin/cli.js add ./docs/policies --recursive --kb-id 2 --security-level 2

# 3. 调试 Hybrid RAG 检索召回与 Rerank 得分
node packages/cli/dist/bin/cli.js search "大额退款人工审批阈值是多少？" --kb-ids 1,2 --top-n 5

# 4. 查看统计或删除文档
node packages/cli/dist/bin/cli.js stats
node packages/cli/dist/bin/cli.js remove 12
```
