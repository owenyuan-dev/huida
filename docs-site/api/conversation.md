# 会话 API

会话 API 管理聊天会话和历史记录。

## 创建会话

创建新的聊天会话。

**端点**: `POST /api/v1/conversations`

**认证**: 不需要（访客可创建）

### 请求参数

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| title | string | 否 | 会话标题 |
| language | string | 否 | 语言（默认：zh） |

### 请求示例

```bash
curl -X POST http://localhost:3000/api/v1/conversations \
  -H "Content-Type: application/json" \
  -d '{
    "title": "产品咨询",
    "language": "zh"
  }'
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": {
    "id": "conv_001",
    "title": "产品咨询",
    "language": "zh",
    "createdAt": "2024-01-01T00:00:00.000Z"
  }
}
```

---

## 获取会话历史

获取指定会话的所有消息历史。

**端点**: `GET /api/v1/conversations/:conversationId/messages`

**认证**: 不需要

### 请求示例

```bash
curl -X GET http://localhost:3000/api/v1/conversations/conv_001/messages
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": [
    {
      "id": "msg_001",
      "role": "user",
      "content": "你好",
      "createdAt": "2024-01-01T00:00:00.000Z"
    },
    {
      "id": "msg_002",
      "role": "assistant",
      "content": "您好！有什么我可以帮助您的吗？",
      "sources": [],
      "createdAt": "2024-01-01T00:00:01.000Z"
    }
  ]
}
```

---

## 获取会话列表（管理员）

获取所有会话列表，支持分页。

**端点**: `GET /api/v1/conversations`

**认证**: 需要（ADMIN 或 EDITOR 角色）

### 请求参数

| 参数 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| page | number | 否 | 1 | 页码 |
| pageSize | number | 否 | 20 | 每页数量 |

### 请求示例

```bash
curl -X GET "http://localhost:3000/api/v1/conversations?page=1&pageSize=20" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": {
    "conversations": [
      {
        "id": "conv_001",
        "title": "产品咨询",
        "messageCount": 10,
        "createdAt": "2024-01-01T00:00:00.000Z",
        "lastMessageAt": "2024-01-01T00:10:00.000Z"
      }
    ],
    "total": 100,
    "page": 1,
    "pageSize": 20
  }
}
```

---

## 获取分析数据（管理员）

获取仪表盘分析数据。

**端点**: `GET /api/v1/analytics/dashboard`

**认证**: 需要（ADMIN 或 EDITOR 角色）

### 请求示例

```bash
curl -X GET http://localhost:3000/api/v1/analytics/dashboard \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": {
    "totalConversations": 150,
    "totalMessages": 3200,
    "averageMessagesPerConversation": 21.3,
    "topKnowledgeBases": [
      {
        "id": "kb_001",
        "name": "产品文档",
        "hitCount": 850
      }
    ],
    "dailyStats": [
      {
        "date": "2024-01-01",
        "conversations": 25,
        "messages": 320
      }
    ]
  }
}
```

---

## 消息角色说明

| 角色 | 描述 |
|------|------|
| user | 用户消息 |
| assistant | AI 助手回复 |
| system | 系统消息 |

---

## 权限说明

| 端点 | 访客 | 普通用户 | 编辑者 | 管理员 |
|------|------|----------|--------|--------|
| POST /conversations | ✅ | ✅ | ✅ | ✅ |
| GET /conversations/:id/messages | ✅ | ✅ | ✅ | ✅ |
| GET /conversations | ❌ | ❌ | ✅ | ✅ |
| GET /analytics/dashboard | ❌ | ❌ | ✅ | ✅ |
