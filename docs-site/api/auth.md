# 认证 API

认证 API 处理用户登录和身份验证。

## 用户登录

使用用户名和密码进行登录认证。

**端点**: `POST /api/v1/auth/login`

**认证**: 不需要

### 请求参数

| 参数 | 类型 | 必填 | 描述 |
|------|------|------|------|
| username | string | 是 | 用户名 |
| password | string | 是 | 密码 |

### 请求示例

```bash
curl -X POST http://localhost:3000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "admin",
    "password": "password123"
  }'
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "user": {
      "id": "user_123",
      "username": "admin",
      "role": "ADMIN"
    }
  }
}
```

### 响应字段

| 字段 | 类型 | 描述 |
|------|------|------|
| token | string | JWT 访问令牌 |
| user.id | string | 用户 ID |
| user.username | string | 用户名 |
| user.role | string | 用户角色（ADMIN/EDITOR/VISITOR） |

---

## 获取当前用户信息

获取当前登录用户的详细信息。

**端点**: `GET /api/v1/auth/me`

**认证**: 需要（Bearer Token）

### 请求头

```
Authorization: Bearer <token>
```

### 请求示例

```bash
curl -X GET http://localhost:3000/api/v1/auth/me \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": {
    "id": "user_123",
    "username": "admin",
    "role": "ADMIN",
    "createdAt": "2024-01-01T00:00:00.000Z"
  }
}
```

---

## 使用 Token 认证

在需要认证的 API 请求中添加 Authorization 请求头：

```bash
curl -X GET http://localhost:3000/api/v1/protected-endpoint \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"
```
