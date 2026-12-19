import { RouteRecordRaw } from 'vue-router';
import { Layout } from '@/router/constant';
import { renderIcon } from '@/utils/index';
import { SettingsOutline } from '@vicons/ionicons5';

const routes: Array<RouteRecordRaw> = [
  {
    path: '/system',
    name: 'SystemRoot',
    redirect: '/system/settings',
    component: Layout,
    meta: {
      title: 'route.system',
      icon: renderIcon(SettingsOutline),
      sort: 6,
      isRoot: true,
      activeMenu: 'system_settings',
    },
    children: [
      {
        path: 'settings',
        name: 'system_settings',
        meta: {
          title: 'route.setting_system',
          icon: renderIcon(SettingsOutline),
          keepAlive: false,
          permissions: ['system:credentials'],
        },
        component: () => import('@/views/system/settings/index.vue'),
      },
    ],
  },
];

export default routes;
