# API 参考文档

本文档提供汇答服务（Huida Service）后端 API 的完整参考。

## 基础信息

- **Base URL**: `http://localhost:3000/api/v1`
- **认证方式**: JWT Bearer Token
- **内容类型**: `application/json`

## 统一响应格式

所有 API 响应遵循统一格式：

```typescript
// 成功响应
{
  "code": 200,
  "message": "Success",
  "data": { ... }
}

// 错误响应
{
  "code": 400,
  "message": "错误描述",
  "data": null
}
```

## 常见状态码

| 状态码 | 描述 |
|--------|------|
| 200 | 成功 |
| 400 | 请求参数错误 |
| 401 | 未认证 |
| 403 | 无权限 |
| 404 | 资源不存在 |
| 409 | 资源冲突（如重复内容） |
| 500 | 服务器错误 |

---

## 目录

- [聊天 API](./chat.md)
- [认证 API](./auth.md)
- [知识库 API](./knowledge-base.md)
- [会话 API](./conversation.md)
- [路由 API](./route.md)

---

## Swagger 文档

开发环境可访问交互式 API 文档：[http://localhost:3000/documentation](http://localhost:3000/documentation)
