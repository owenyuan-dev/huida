# 04 · 列表页 CRUD 标准范式

> admin-naive 工程指南。按本篇写列表页；实际契约回填 [admin-table-skill](../skills/admin-table-skill.md) §3。

## 1. 页面结构（四件套）

```
views/<Module>/<Page>/
├── index.vue        # 列表页（搜索 + 表格 + 分页 + 弹窗挂载）
├── columns.ts       # 表格列配置（render 用 h/JSX）
└── components/
    └── EditModal.vue # 新增/编辑弹窗（独立组件，v-model:show）
```

## 2. 分页契约（先与后端对齐，全项目唯一）

示例 A（嵌套 pageVO）：

```ts
interface PageReq<T> { data?: T; pageVO?: { current: number; size: number } }
interface PageRes<T> { records: T[]; current: number; size: number; total: number }
// API 类型：XxxPageReq = PageReq<XxxQuery> / XxxPageRes = PageRes<XxxVO>
```

坑：后端 Long 序列化为字符串时，`total` 绑 NDataTable 前必须 `Number(res.total)`。

## 3. 加载函数模板

```ts
const loading = ref(false);
const list = ref<XxxVO[]>([]);
const pagination = reactive({ current: 1, size: 10, total: 0 });
const query = reactive<XxxQuery>({});

async function load() {
  loading.value = true;
  try {
    const res = await xxxPage({ data: { ...query }, pageVO: { current: pagination.current, size: pagination.size } });
    list.value = res.records;
    pagination.total = Number(res.total);
  } finally { loading.value = false; }
}
```

## 4. columns 与操作列

- 简单文本 `key` 直出；状态 / 枚举用 `render` + NTag；操作列固定最右、定宽。
- 操作按钮按权限码显隐：`v-auth="AuthKeys.XxxEdit"`（见 [03 认证与权限](./03-auth-and-permission.md)）。
- 删除必须二次确认（NPopconfirm）。

## 5. 弹窗编辑

- EditModal 独立组件：`v-model:show` + `model`（编辑时传行数据，新增传空）。
- NForm + rules 校验，`validate()` 通过才提交；提交成功 `emit('saved')` → 列表 `reload()`。

## 6. 验收清单

- [ ] 搜索 / 重置 / 翻页 / 改 pageSize 全部正确（受控分页）。
- [ ] loading 与空态正常。
- [ ] 新增 / 编辑 / 删除闭环，删除有确认。
- [ ] 操作按钮权限正确（无权限不出现 / 置灰）。
