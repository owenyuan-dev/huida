/**
 * router-example.ts — vue-router 模块化路由示例（接入参考，非强制结构）
 *
 * 详见 ../skills/vue-router-skill.md
 * 接入者：替换 meta 字段 / 路由清单为你的业务实际。
 */
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router';
import { useUserStore } from '@/store/user';

export const ROUTES = {
  LOGIN: '/login',
  HOME: '/dashboard',
  FORBIDDEN: '/403',
  NOT_FOUND: '/:pathMatch(.*)*',
} as const;

const routes: RouteRecordRaw[] = [
  { path: '/login', name: 'login', component: () => import('@/views/login/index.vue'), meta: { layout: 'blank', title: '登录' } },
  {
    path: '/',
    name: 'layout',
    component: () => import('@/layouts/BasicLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: 'dashboard', name: 'dashboard', component: () => import('@/views/dashboard/index.vue'), meta: { title: '首页', icon: 'HomeOutline' } },
      { path: 'system/user', name: 'system-user', component: () => import('@/views/system/user.vue'), meta: { title: '用户管理', icon: 'UserOutline', roles: ['admin'], keepAlive: true } },
      // 动态路由由 initDynamicRoutes() 注入（见 admin-permission-skill）
    ],
  },
  { path: '/403', name: '403', component: () => import('@/views/error/403.vue'), meta: { layout: 'blank' } },
  { path: '/:pathMatch(.*)*', name: '404', component: () => import('@/views/error/404.vue'), meta: { layout: 'blank' } },
];

const router = createRouter({ history: createWebHistory(), routes });

router.beforeEach(async (to) => {
  const userStore = useUserStore();
  if (to.meta.requiresAuth && !userStore.token) {
    return { name: 'login', query: { redirect: to.fullPath } };
  }
  if (to.meta.roles?.length && !to.meta.roles.some(r => userStore.roles.includes(r as string))) {
    return { name: '403' };
  }
  if (to.meta.title) document.title = `${to.meta.title} - 后台`;
});

export default router;
