# 知识库 API

知识库 API 提供知识库和文档的完整管理功能。

## 知识库管理

### 获取知识库列表

获取所有知识库或按状态筛选。

**端点**: `GET /api/v1/knowledge-bases`

**认证**: 需要

### 请求参数

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| status | string | 否 | 按状态筛选（active/inactive） |

### 请求示例

```bash
curl -X GET "http://localhost:3000/api/v1/knowledge-bases?status=active" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": [
    {
      "id": "kb_001",
      "name": "产品文档",
      "description": "公司产品相关文档",
      "status": "active",
      "createdAt": "2024-01-01T00:00:00.000Z"
    }
  ]
}
```

---

### 创建知识库

创建新的知识库。

**端点**: `POST /api/v1/knowledge-bases`

**认证**: 需要

### 请求参数

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| name | string | 是 | 知识库名称 |
| description | string | 否 | 知识库描述 |
| priority | string | 否 | 优先级 |

### 请求示例

```bash
curl -X POST http://localhost:3000/api/v1/knowledge-bases \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "name": "技术文档",
    "description": "技术团队知识库"
  }'
```

---

### 获取知识库详情

获取指定知识库的详细信息。

**端点**: `GET /api/v1/knowledge-bases/:id`

**认证**: 需要

### 请求示例

```bash
curl -X GET http://localhost:3000/api/v1/knowledge-bases/kb_001 \
  -H "Authorization: Bearer YOUR_TOKEN"
```

---

### 更新知识库状态

更新知识库的状态。

**端点**: `PATCH /api/v1/knowledge-bases/:id`

**认证**: 需要

### 请求参数

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| status | string | 是 | 新状态（active/inactive） |

---

### 删除知识库

删除指定的知识库及其所有文档。

**端点**: `DELETE /api/v1/knowledge-bases/:id`

**认证**: 需要

### 请求示例

```bash
curl -X DELETE http://localhost:3000/api/v1/knowledge-bases/kb_001 \
  -H "Authorization: Bearer YOUR_TOKEN"
```

---

## 文档管理

### 获取文档列表

获取知识库中的文档列表，支持分页。

**端点**: `GET /api/v1/knowledge-bases/:kbId/documents`

**认证**: 需要

### 请求参数

| 参数 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| page | number | 否 | 1 | 页码 |
| limit | number | 否 | 10 | 每页数量 |
| status | string | 否 | - | 按状态筛选 |

### 请求示例

```bash
curl -X GET "http://localhost:3000/api/v1/knowledge-bases/kb_001/documents?page=1&limit=20" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": {
    "documents": [
      {
        "id": "doc_001",
        "filename": "user-guide.pdf",
        "fileType": "application/pdf",
        "fileSize": 1024000,
        "status": "completed",
        "createdAt": "2024-01-01T00:00:00.000Z"
      }
    ],
    "total": 100,
    "page": 1,
    "limit": 20
  }
}
```

---

### 上传文档

向知识库上传文档，系统会自动解析并进行向量化。

**端点**: `POST /api/v1/knowledge-bases/:kbId/documents`

**认证**: 需要

**Content-Type**: `multipart/form-data`

### 请求参数

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| file | File | 是 | 要上传的文件 |
| force | boolean | 否 | 强制上传（忽略重复检测） |
| chunkSize | number | 否 | 文本分块大小 |
| chunkOverlap | number | 否 | 分块重叠大小 |

### 支持的文件类型

- 文本文件：`.txt`, `.md`, `.csv`
- PDF 文档：`.pdf`
- Office 文档：`.docx`, `.xlsx`, `.pptx`
- 图片：`.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`
- 网页：`.html`

### 文件大小限制

- 最大文件大小：100MB

### 请求示例

```bash
curl -X POST http://localhost:3000/api/v1/knowledge-bases/kb_001/documents \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@/path/to/document.pdf"
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": {
    "id": "doc_001",
    "filename": "document.pdf",
    "status": "processing",
    "chunks": 15
  }
}
```

---

### 获取文档预览

获取文档的解析内容和元数据。

**端点**: `GET /api/v1/knowledge-bases/:kbId/documents/:docId/preview`

**认证**: 需要

### 请求示例

```bash
curl -X GET http://localhost:3000/api/v1/knowledge-bases/kb_001/documents/doc_001/preview \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": {
    "id": "doc_001",
    "filename": "document.pdf",
    "content": "文档的文本内容...",
    "metadata": {
      "pages": 10,
      "author": "张三",
      "createdAt": "2024-01-01"
    }
  }
}
```

---

### 更新文档状态

更新文档的处理状态。

**端点**: `PATCH /api/v1/knowledge-bases/:kbId/documents/:docId/status`

**认证**: 需要

### 请求参数

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| status | string | 是 | 新状态（completed/failed/pending） |

---

### 批量更新文档状态

批量更新多个文档的状态。

**端点**: `PATCH /api/v1/knowledge-bases/:kbId/documents/batch-status`

**认证**: 需要

### 请求参数

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| ids | string[] | 是 | 文档 ID 数组 |
| status | string | 是 | 新状态 |

### 请求示例

```bash
curl -X PATCH http://localhost:3000/api/v1/knowledge-bases/kb_001/documents/batch-status \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "ids": ["doc_001", "doc_002"],
    "status": "active"
  }'
```

---

### 删除文档

删除指定文档及其向量数据。

**端点**: `DELETE /api/v1/knowledge-bases/:kbId/documents/:docId`

**认证**: 需要

### 请求示例

```bash
curl -X DELETE http://localhost:3000/api/v1/knowledge-bases/kb_001/documents/doc_001 \
  -H "Authorization: Bearer YOUR_TOKEN"
```

---

## 内容块管理

### 获取文档内容块

获取文档的所有分块内容。

**端点**: `GET /api/v1/knowledge-bases/:kbId/documents/:docId/chunks`

**认证**: 需要

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": [
    {
      "id": "chunk_001",
      "content": "这是第一段内容...",
      "summary": "内容摘要",
      "index": 0
    }
  ]
}
```

---

### 更新内容块

更新指定内容块的内容。

**端点**: `PATCH /api/v1/knowledge-bases/chunks/:chunkId`

**认证**: 需要

### 请求参数

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| content | string | 是 | 新内容 |
| summary | string | 否 | 内容摘要 |

---

### 删除内容块

删除指定的内容块。

**端点**: `DELETE /api/v1/knowledge-bases/chunks/:chunkId`

**认证**: 需要

---

## 错误代码

| 错误代码 | 描述 |
|----------|------|
| 400 | 未上传文件 |
| 400 | 文件大小超出限制 |
| 400 | 不支持的文件类型 |
| 409 | 文档内容重复 |
| 500 | 文件解析失败 |
| 500 | 保存源文件失败 |
