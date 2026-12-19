# 知识库 API

以下接口由 Python AI 引擎提供，统一前缀 `/rag-api/api/v1`（开发直连为 `:8000/api/v1`）。管理接口需要 `X-Admin-Key`（或 Bearer 管理员密钥）。

## 1. 知识库

### 获取知识库列表
- `GET /kbs`
- 响应：`{ "items": [{ "id", "name", "description", "department_code", "created_at" }] }`

### 创建知识库
- `POST /kbs`
- Header：`X-Admin-Key: <ADMIN_API_KEY>`
- Body：
```json
{
  "name": "docs-zh",
  "description": "公开中文文档",
  "department_code": "public"
}
```

## 2. 文档

### 获取文档列表
- `GET /documents?kb_id=<id>`
- 鉴权：管理员或内部服务令牌
- 返回包含 `id`、`filename`、`file_hash`、`status`、`security_level`、`source_url`、`chunk_count`。

### 上传文档
- `POST /documents/upload`
- Header：`X-Admin-Key`
- Content-Type：`multipart/form-data`
- 字段：
  - `file`：PDF / DOCX / XLSX / MD / TXT
  - `kb_id`：目标知识库
  - `parse_engine`：`smart_auto` | `pymupdf` | `vision_ocr`
  - `chunk_strategy`：`parent_child` | `recursive` | `contextual`
  - `security_level`：`1` 公开 | `2` 内部 | `3` 机密
  - `source_url`：可选引用链接（http/https，最长 500 字符）
  - `dedup_strategy`：`skip` | `replace` | `allow`
  - `async_mode`：大文件可设为 `true`

### 文档状态 / 切片 / 删除
- `GET /documents/{doc_id}/status`
- `GET /documents/{doc_id}/chunks`
- `DELETE /documents/{doc_id}`

## 3. 问答与联系表单

### 溯源问答
- `POST /chat`（同步）或 `POST /chat/stream`（SSE）
- 公开挂件 Header：`X-Widget-Key`
- Body：`question`、可选 `language`（`zh`/`en`/`auto`）、`kb_ids` 与检索开关
- 返回的 citations 包含 `source_url` 与 `heading_path`，可直接跳转来源。

### 联系表单
- `POST /contact`，Header：`X-Widget-Key`
- Body：`name`、`contact`、`message`、`consent`，可选 `transcript`、`page_url`、`language`
- 管理员列表/更新：`GET /contact`、`PATCH /contact/{id}`、`GET /contact/export.csv`
