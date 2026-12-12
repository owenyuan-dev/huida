---
applicable_flavors: [admin-naive]
---
# Admin Table Skill

> 管理后台列表页 CRUD 标准结构（搜索表单 + NDataTable + 分页 + 弹窗编辑）。§3 项目占位由接入者按实际回填。

## §1 目标

统一列表页写法，复用 CRUD 模板，避免每个列表页重复造轮子。

## §2 适用场景

- `src/views/**` 下的列表页（订单列表 / 用户列表 / 商品列表 等）。

## §3 项目占位（接入者填）

- [ ] **分页接口契约**（★ 与后端对齐后回填，全项目唯一）：
  - 示例 A（嵌套 pageVO）：请求 `PageReq<T> = { data?: T; pageVO?: { current: number; size: number } }`，响应 `PageRes<T> = { records: T[]; current: number; size: number; total: number }`。
  - 示例 B（扁平）：请求 `{ page: number; pageSize: number; ...query }`，响应 `{ list: T[]; total: number }`。
- [ ] **列表页骨架组件**（若有封装则填）：组件路径与 props / 插槽（示例：`src/layout/FormLayout.vue`，接收 `isLoading` / `tableData` / `tableColumns` / `pagination`，提供 `#searchForm` 插槽，回调 `paginationChange` / `selectedKeysChange`）；通用表格组件（示例 `src/components/LTable`）。
- [ ] 搜索表单字段（每个列表页的实际筛选字段）。
- [ ] columns 定义（每列的字段名 / 标题 / 渲染方式）。
- [ ] 操作列按钮（编辑 / 删除 / 详情 + 权限码控制）。
- [ ] 新增/编辑弹窗表单字段与公共弹窗组件（示例 `JModal` / `EditModal`）。
- [ ] 空态组件（示例 `JEmpty`，或 NDataTable 默认空态）。

## §4 基础规则

### 标准结构

有骨架组件时用骨架组件模式（推荐）；无封装时用裸 NDataTable 模式。

**模式一：骨架组件（示例：FormLayout + #searchForm 插槽）**
```vue
<template>
  <div class="xxx-page inner-page-height">
    <FormLayout
      :isLoading="loading"
      :tableData="list"
      :tableColumns="columns"
      :pagination="pagination"
      @paginationChange="onPaginationChange"
    >
      <template #searchForm>
        <NForm label-placement="left" size="small">
          <NFormItem label="状态">
            <NSelect v-model:value="query.status" :options="statusOpts" clearable />
          </NFormItem>
          <NButton type="primary" size="small" @click="onSearch">筛选</NButton>
          <NButton size="small" @click="onReset">重置</NButton>
        </NForm>
      </template>
    </FormLayout>

    <!-- 新增/编辑弹窗：独立组件 -->
    <EditModal v-model:show="editVisible" :model="current" @saved="reload" />
  </div>
</template>
```

**模式二：裸 NDataTable（无封装时）**
```vue
<n-form inline :model="query">
  <n-form-item label="状态"><n-select v-model:value="query.status" :options="statusOpts" /></n-form-item>
  <n-button type="primary" @click="onSearch">查询</n-button>
  <n-button @click="onReset">重置</n-button>
</n-form>
<n-data-table :columns="columns" :data="list" :loading="loading" remote
  :pagination="pagination" @update:page="onPage" @update:page-size="onPageSize" />
<EditModal v-model:show="editVisible" :model="current" @saved="reload" />
```

### columns 配置化 + render

```ts
const columns = [
  { title: '名称', key: 'name' },
  { title: '状态', key: 'status', render: (row) => h(NTag, { type: row.status ? 'success' : 'error' }, { default: () => row.status ? '启用' : '禁用' }) },
  {
    title: '操作', key: 'actions', width: 180,
    render: (row) => h('div', [
      h(NButton, { size: 'small', onClick: () => onEdit(row) }, { default: () => '编辑' }),
      h(PopconfirmDelete, { onConfirm: () => onDelete(row.id) }),
    ]),
  },
];
```
- 简单文本直接 `key`；状态/枚举/操作用 `render`（h 函数或 JSX）。
- 操作列统一放最右，宽度固定；操作按钮按权限码控制显隐（见 [admin-permission](./admin-permission-skill.md)）。

### 分页受控（对接分页契约）

```ts
// 示例 A（PageReq / PageRes）
const pagination = reactive({ current: 1, size: 10, total: 0 });
async function load() {
  loading.value = true;
  const res = await xxxPage({ data: { ...query }, pageVO: { current: pagination.current, size: pagination.size } });
  list.value = res.records;
  pagination.total = Number(res.total);   // ★ 后端 total 可能为字符串，绑 NDataTable 前转 Number
  loading.value = false;
}
```

- 分页契约**类型化**：`XxxPageReq = PageReq<XxxQuery>` / `XxxPageRes = PageRes<XxxVO>`，与 `<HTTP_LAYER>` 类型声明同源。
- **total 字符串坑**：后端 Long 序列化为字符串时 `itemCount` / `total` 必须转 Number，否则分页组件失效。

### loading / empty

- `loading` 绑表格 `:loading`（骨架组件模式透传 `isLoading`）。
- 空数据用公共空态组件或 NDataTable 默认空态，无需每页自建。

### 新增/编辑弹窗

- 用 NModal（或公共 JModal 类组件）+ NForm（独立 EditModal 组件），`v-model:show` 控制。
- 保存后 emit `saved` → 列表 `reload()`。

## §5 Review Checklist

- [ ] 列表是否复用标准结构（骨架组件或裸表格 + 搜索 + 分页 + 弹窗）？
- [ ] columns 是否配置化（render 处理状态/操作）？
- [ ] 分页是否受控且对齐项目分页契约（§3 回填值）？total 是否做了 Number 转换？
- [ ] loading / empty 是否处理？
- [ ] 新增/编辑是否用独立弹窗组件（非内联）？
- [ ] 删除是否二次确认（Popconfirm）？
- [ ] 操作按钮权限是否用权限码常量 + v-auth / hasAuth 控制？
