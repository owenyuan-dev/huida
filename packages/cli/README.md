# @huida/cli (`huida-cli`)

Huida（慧答）v2 企业内网知识库批量灌库与检索调试命令行工具（零外部云依赖，原生基于 Node.js 20+ `fetch` / `FormData`）。

## 常用命令

```bash
# 1. 初始化内网 FastAPI 端点与管理员 Key
huida-cli init

# 2. 按知识库与文档密级批量上传目录（支持 PDF / DOCX / XLSX / MD / TXT）
huida-cli add ./docs/policies --recursive --kb-id 2 --security-level 2 --parse-engine smart_auto

# 3. 调试 Hybrid RAG 检索召回与 Rerank 得分
huida-cli search "大额退款人工审批阈值是多少？" --kb-ids 1,2 --top-n 5

# 4. 查看企业知识库统计
huida-cli stats

# 5. 删除指定文档或清空指定知识库
huida-cli remove 12 13
huida-cli clear --kb-id 2
```

## 本地构建

```bash
pnpm --dir packages/cli install
pnpm --dir packages/cli type-check
pnpm --dir packages/cli build
```
