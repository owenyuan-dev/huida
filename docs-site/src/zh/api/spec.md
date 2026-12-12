# 接口文档 (API Documentation)

## 1. REST API 规范 (REST API Spec)

- **基础 URL**: `http://<host>:3000/api/v1`
- **数据格式**: JSON (部分接口支持 SSE 流式返回)
- **响应格式**: 统一响应结构 (ApiResponse)

```json
{
  "code": 200,          // 状态码 (200: 成功, 4xx/5xx: 错误)
  "message": "success", // 提示信息
  "data": { ... }       // 业务数据
}
```

> **在线文档**: 启动后端服务后，访问 [http://localhost:3000/documentation](http://localhost:3000/documentation) 查看交互式 Swagger UI。

## 2. 核心接口说明 (Core Endpoints)

### 💬 发送对话 (Chat)

提交用户问题，获取 RAG 增强后的回答。支持流式输出 (SSE)。

- **URL**: `/api/v1/chat`
- **Method**: `POST`
- **Content-Type**: `application/json`
- **Response-Type**: `text/event-stream` (推荐) 或 `application/json`

#### 请求参数 (Request)

| 参数名 | 类型 | 必选 | 描述 | 默认值 |
|Data Type|Type|Required|Description|Default|
| `message` | string | 是 | 用户的问题内容 | - |
| `language` | string | 否 | 期望回答的语言代码 (en, zh) | 'en' |
| `conversationId` | string | 否 | 会话 ID，用于关联上下文历史 | - |
| `history` | array | 否 | 手动传入的对话历史 (若传 conversationId 可省略) | [] |
| `deepThinking` | boolean | 否 | 是否开启深度思考模式 | false |

#### 响应数据 (Response)

**流式响应 (SSE)**:
服务器将通过 Server-Sent Events 推送数据块。每块数据为 JSON 格式：

```json
data: {"type": "content", "content": "您好"}
data: {"type": "content", "content": "，"}
data: {"type": "content", "content": "请问有什么..."}
data: {"type": "meta", "id": "msg-uuid..."}
data: [DONE]
```

#### 示例 (Example)

**请求:**

```bash
curl -X POST http://localhost:3000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "如何配置 API Key?",
    "language": "zh",
    "deepThinking": true
  }'
```

## 3. 认证与权限 (Authentication)

本项目支持 **JWT (JSON Web Token)** 认证。

- **登录接口**: `POST /api/v1/auth/login`
  - **Request**: `{ "username": "...", "password": "..." }`
  - **Response**: `{ "token": "...", "user": { ... } }`

- **鉴权方式**: 
  - 在 Request Header 中添加: `Authorization: Bearer <your_token>`

- **权限模型**: 
  - 基于角色的访问控制 (RBAC)
  - 默认角色: `ADMIN` (管理员), `EDITOR` (编辑), `VIEWER` (访客)

## 4. 会话与反馈 (Conversation & Feedback)

用于管理用户会话和历史记录。

### 4.1 创建会话
- **URL**: `POST /api/v1/conversations`
- **Body**: 
  ```json
  { 
    "visitorId": "user-123", 
    "source": "widget" 
  }
  ```
- **Response**: `{ "id": "conv-uuid", ... }`

### 4.2 获取会话历史
- **URL**: `GET /api/v1/conversations/:conversationId/messages`
- **Response**: 消息列表

### 4.3 获取所有会话 (Admin)
- **URL**: `GET /api/v1/conversations`
- **Query**: `page=1&pageSize=10`
- **Auth**: Admin/Editor Only

## 5. 监控与统计 (Analytics)

### 5.1 获取看板数据
- **URL**: `GET /api/v1/analytics/dashboard`
- **Auth**: Admin/Editor Only
- **Response**:
  ```json
  {
    "totalConversations": 100,
    "totalMessages": 500,
    "avgMessagesPerConversation": 5,
    "intentStats": {
      "CHECK_DELIVERY": 80,
      "COMPLAINT": 10,
      "GENERAL_QA": 10
    }
  }
  ```

## 6. 知识库管理 (Knowledge Base)

详细文档请参考 [KB API 文档](./kb-api.md)。

- **获取列表**: `GET /api/v1/knowledge-bases`
- **创建知识库**: `POST /api/v1/knowledge-bases`
- **上传文档**: `POST /api/v1/knowledge-bases/:id/documents`
