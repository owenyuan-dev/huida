# admin-naive skills 路由

> 本 flavor 专属 skill。配合 `.agents/skills/core/` 通用 skill 使用。

| skill | 何时读 |
|------|-------|
| [naive-ui-skill](./naive-ui-skill.md) | 用 `N*` 组件 / 主题 / 消息 API（每次开发必读） |
| [vue-router-skill](./vue-router-skill.md) | 路由组织 / 守卫 / 懒加载 / meta |
| [admin-layout-skill](./admin-layout-skill.md) | 全局 Layout / 菜单 / 标签页 / 面包屑 |
| [admin-table-skill](./admin-table-skill.md) | 列表页 CRUD（NDataTable + 搜索 + 分页 + 弹窗） |
| [admin-permission-skill](./admin-permission-skill.md) | 权限 / 动态路由 / 菜单生成 / 按钮级指令 |

**+ shared 通用 skill**（按任务类型补读）：`vue3-typescript` / `api` / `pinia` / `component` / `composables` / `review` / `testing` / `quality-gates` / `release` / `git-mr` 等。非本场景的 skill 由 `applicable_flavors` frontmatter 自动过滤。

通用任务路由（需求分析 / BugFix / Review / 发布等）见 `.agents/workflows/` 对应 workflow。
