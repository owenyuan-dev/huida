# 知识库管理 API 文档

## 1. 知识库 (Knowledge Base)

### 1.1 获取知识库列表
- **URL**: `GET /knowledge-bases`
- **Query**:
  - `status`: `enabled` | `disabled` (可选)
- **Response**:
  ```json
  {
    "code": 0,
    "data": [
      {
        "id": "uuid",
        "name": "KB Name",
        "description": "Description",
        "status": "enabled",
        "createdAt": "2024-01-01T00:00:00.000Z",
        "_count": {
          "documents": 10
        }
      }
    ]
  }
  ```

### 1.2 创建知识库
- **URL**: `POST /knowledge-bases`
- **Body**:
  ```json
  {
    "name": "KB Name",
    "description": "Description",
    "priority": "normal"
  }
  ```

### 1.3 更新知识库状态
- **URL**: `PATCH /knowledge-bases/:id/status`
- **Body**:
  ```json
  {
    "status": "enabled" // or "disabled"
  }
  ```

### 1.4 删除知识库
- **URL**: `DELETE /knowledge-bases/:id`

## 2. 文档 (Document)

### 2.1 上传文档
- **URL**: `POST /knowledge-bases/:kbId/documents`
- **Header**: `Content-Type: multipart/form-data`
- **Body**:
  - `file`: (File) 支持 PDF, DOCX, DOC, PPT, PPTX, Images, Text, Markdown
- **Response**:
  ```json
  {
    "code": 0,
    "data": {
      "id": "uuid",
      "filename": "file.pdf",
      "status": "enabled",
      ...
    }
  }
  ```

### 2.2 更新文档状态
- **URL**: `PATCH /knowledge-bases/:kbId/documents/:docId/status`
- **Body**:
  ```json
  {
    "status": "enabled" // or "disabled"
  }
  ```

### 2.3 批量更新文档状态
- **URL**: `PATCH /knowledge-bases/:kbId/documents/batch-status`
- **Body**:
  ```json
  {
    "ids": ["docId1", "docId2"],
    "status": "disabled"
  }
  ```

### 2.4 删除文档
- **URL**: `DELETE /knowledge-bases/:kbId/documents/:docId`

### 2.5 获取文档预览
- **URL**: `GET /knowledge-bases/:kbId/documents/:docId/preview`

## 3. 切片管理 (Chunks)

### 3.1 获取文档切片
- **URL**: `GET /knowledge-bases/:kbId/documents/:docId/chunks`
- **Auth**: Admin/Editor Only
- **Response**: 切片列表

### 3.2 更新切片内容
- **URL**: `PATCH /knowledge-bases/chunks/:chunkId`
- **Body**:
  ```json
  {
    "content": "Updated chunk content..."
  }
  ```
- **Auth**: Admin/Editor Only

### 3.3 删除切片
- **URL**: `DELETE /knowledge-bases/chunks/:chunkId`
- **Auth**: Admin/Editor Only
