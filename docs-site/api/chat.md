# 聊天 API

聊天 API 提供 RAG（检索增强生成）问答功能。

## 发送消息

向 AI 发送问题并获取基于知识库的回答。

**端点**: `POST /api/v1/chat`

**认证**: 不需要

### 请求参数

| 参数 | 类型 | 必填 | 默认值 | 描述 |
|------|------|------|--------|------|
| message | string | 是 | - | 用户问题 |
| language | string | 否 | en | 语言代码（如: zh, en） |
| conversationId | string | 否 | - | 会话 ID，用于保持上下文 |
| history | array | 否 | [] | 聊天历史（可选） |
| deepThinking | boolean | 否 | false | 是否启用深度思考模式 |

### 请求示例

```bash
curl -X POST http://localhost:3000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "什么是人工智能？",
    "language": "zh"
  }'
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": {
    "answer": "人工智能（Artificial Intelligence，简称 AI）是计算机科学的一个分支...",
    "sources": [
      {
        "filename": "AI百科.pdf",
        "documentId": "doc_123",
        "similarity": 0.95
      }
    ],
    "usage": {
      "promptTokens": 150,
      "completionTokens": 200,
      "totalTokens": 350
    }
  }
}
```

### 响应字段

| 字段 | 类型 | 描述 |
|------|------|------|
| answer | string | AI 回答内容 |
| sources | array | 参考来源列表 |
| sources[].filename | string | 来源文件名 |
| sources[].documentId | string | 文档 ID |
| sources[].similarity | number | 相似度评分（0-1） |
| usage | object | Token 使用统计 |
