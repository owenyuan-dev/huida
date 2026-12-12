<!--
  layout-example.vue — 后台全局 Layout 示例（接入参考）
  详见 ../skills/admin-layout-skill.md
  接入者：替换菜单来源 / 标签页策略为你的实际。
-->
<script setup lang="ts">
import { computed, h, ref } from 'vue';
import { useRoute, useRouter, type RouteRecordRaw } from 'vue-router';
import { NLayout, NLayoutSider, NLayoutHeader, NLayoutContent, NMenu, NIcon, type MenuOption } from 'naive-ui';

const collapsed = ref(false);
const route = useRoute();
const router = useRouter();

// 菜单来源：路由表生成（静态示例；动态见 admin-permission-skill）
const menuOptions = computed<MenuOption[]>(() => {
  const layoutRoute = router.getRoutes().find(r => r.name === 'layout');
  return (layoutRoute?.children ?? [])
    .filter(r => !r.meta?.hidden)
    .map(r => ({
      label: r.meta?.title as string,
      key: r.path,
      icon: r.meta?.icon ? () => h(NIcon, null, { default: () => h(resolveIcon(r.meta!.icon as string)) }) : undefined,
    }));
});

const activeKey = computed(() => route.path);
function onMenuSelect(key: string) { router.push(key); }

const breadcrumbs = computed(() => route.matched.filter(r => r.meta?.title).map(r => r.meta!.title as string));
</script>

<template>
  <n-layout has-sider position="absolute">
    <n-layout-sider v-model:collapsed="collapsed" :width="220" bordered collapse-mode="width" show-trigger>
      <div class="logo">{{ collapsed ? 'A' : 'Admin' }}</div>
      <n-menu :options="menuOptions" :value="activeKey" @update:value="onMenuSelect" />
    </n-layout-sider>
    <n-layout>
      <n-layout-header bordered style="height:56px;display:flex;align-items:center;justify-content:space-between;padding:0 16px;">
        <n-breadcrumb>
          <n-breadcrumb-item v-for="(t, i) in breadcrumbs" :key="i">{{ t }}</n-breadcrumb-item>
        </n-breadcrumb>
        <UserDropdown />
      </n-layout-header>
      <n-layout-content style="padding:16px;">
        <router-view />
      </n-layout-content>
    </n-layout>
  </n-layout>
</template>
