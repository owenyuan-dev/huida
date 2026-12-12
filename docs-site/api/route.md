# 路由 API

路由 API 用于动态获取前端路由配置。

## 获取路由配置

获取当前用户的路由配置，用于动态生成前端菜单。

**端点**: `GET /api/v1/routes`

**认证**: 需要

### 请求示例

```bash
curl -X GET http://localhost:3000/api/v1/routes \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### 响应示例

```json
{
  "code": 200,
  "message": "Success",
  "data": [
    {
      "path": "/home",
      "name": "Home",
      "component": "views/home/index.vue",
      "meta": {
        "title": "首页",
        "icon": "home",
        "order": 1
      }
    },
    {
      "path": "/knowledge",
      "name": "Knowledge",
      "meta": {
        "title": "知识库管理",
        "icon": "book",
        "order": 2
      },
      "children": [
        {
          "path": "/knowledge/list",
          "name": "KnowledgeList",
          "component": "views/knowledge/list/index.vue",
          "meta": {
            "title": "知识库列表"
          }
        }
      ]
    }
  ]
}
```

### 响应字段

| 字段 | 类型 | 描述 |
|------|------|------|
| path | string | 路由路径 |
| name | string | 路由名称 |
| component | string | 组件路径 |
| meta.title | string | 菜单标题 |
| meta.icon | string | 菜单图标 |
| meta.order | number | 排序序号 |
| children | array | 子路由 |

---

## 基于角色的路由

返回的路由配置会根据用户角色进行过滤：

| 角色 | 可访问路由 |
|------|-----------|
| VISITOR | 首页、聊天页面 |
| EDITOR | 首页、聊天、知识库管理 |
| ADMIN | 所有路由 |
