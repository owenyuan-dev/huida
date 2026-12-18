import { RouteRecordRaw } from 'vue-router';
import { Layout } from '@/router/constant';
import { renderIcon } from '@/utils/index';
import {
  ChatbubbleEllipsesOutline,
  LibraryOutline,
  FlaskOutline,
  StatsChartOutline,
  SparklesOutline,
  ShieldCheckmarkOutline,
  MailUnreadOutline,
} from '@vicons/ionicons5';

const routes: Array<RouteRecordRaw> = [
  {
    path: '/rag',
    name: 'RagRoot',
    redirect: '/rag/chat',
    component: Layout,
    meta: {
      title: 'route.rag_chat',
      icon: renderIcon(ChatbubbleEllipsesOutline),
      sort: 0,
      isRoot: true,
      activeMenu: 'rag_chat',
    },
    children: [
      {
        path: 'chat',
        name: 'rag_chat',
        meta: {
          title: 'route.rag_chat',
          icon: renderIcon(ChatbubbleEllipsesOutline),
          affix: true,
          keepAlive: true,
          permissions: ['chat:view'],
        },
        component: () => import('@/views/rag/chat/index.vue'),
      },
    ],
  },
  {
    path: '/knowledge',
    name: 'KnowledgeRoot',
    redirect: '/knowledge/manage',
    component: Layout,
    meta: {
      title: 'route.rag_knowledge',
      icon: renderIcon(LibraryOutline),
      sort: 1,
      isRoot: true,
      activeMenu: 'rag_knowledge',
    },
    children: [
      {
        path: 'manage',
        name: 'rag_knowledge',
        meta: {
          title: 'route.rag_knowledge',
          icon: renderIcon(LibraryOutline),
          keepAlive: true,
          permissions: ['knowledge:view'],
        },
        component: () => import('@/views/rag/knowledge/index.vue'),
      },
    ],
  },
  {
    path: '/retrieve',
    name: 'RetrieveRoot',
    redirect: '/retrieve/debug',
    component: Layout,
    meta: {
      title: 'route.rag_debug',
      icon: renderIcon(FlaskOutline),
      sort: 2,
      isRoot: true,
      activeMenu: 'rag_debug',
    },
    children: [
      {
        path: 'debug',
        name: 'rag_debug',
        meta: {
          title: 'route.rag_debug',
          icon: renderIcon(FlaskOutline),
          keepAlive: true,
          permissions: ['debug:view'],
        },
        component: () => import('@/views/rag/debug/index.vue'),
      },
    ],
  },
  {
    path: '/evaluation',
    name: 'EvaluationRoot',
    redirect: '/evaluation/monitor',
    component: Layout,
    meta: {
      title: 'route.rag_evaluation',
      icon: renderIcon(StatsChartOutline),
      sort: 3,
      isRoot: true,
      activeMenu: 'rag_evaluation',
    },
    children: [
      {
        path: 'monitor',
        name: 'rag_evaluation',
        meta: {
          title: 'route.rag_evaluation',
          icon: renderIcon(StatsChartOutline),
          keepAlive: true,
          permissions: ['evaluation:view'],
        },
        component: () => import('@/views/rag/evaluation/index.vue'),
      },
    ],
  },
  {
    path: '/leads',
    name: 'LeadsRoot',
    redirect: '/leads/contacts',
    component: Layout,
    meta: {
      title: 'route.rag_contacts',
      icon: renderIcon(MailUnreadOutline),
      sort: 5,
      isRoot: true,
      activeMenu: 'rag_contacts',
    },
    children: [
      {
        path: 'contacts',
        name: 'rag_contacts',
        meta: {
          title: 'route.rag_contacts',
          icon: renderIcon(MailUnreadOutline),
          keepAlive: true,
          permissions: ['leads:view'],
        },
        component: () => import('@/views/rag/contacts/index.vue'),
      },
    ],
  },
  {
    path: '/agent',
    name: 'AgentRoot',
    redirect: '/agent/copilot',
    component: Layout,
    meta: {
      title: 'route.rag_agent',
      icon: renderIcon(SparklesOutline),
      sort: 4,
      alwaysShow: true,
    },
    children: [
      {
        path: 'copilot',
        name: 'rag_agent',
        meta: {
          title: 'route.rag_agent',
          icon: renderIcon(SparklesOutline),
          keepAlive: true,
          permissions: ['agent:view'],
        },
        component: () => import('@/views/rag/agent/index.vue'),
      },
      {
        path: 'approvals',
        name: 'rag_approvals',
        meta: {
          title: 'route.rag_approvals',
          icon: renderIcon(ShieldCheckmarkOutline),
          keepAlive: false,
          permissions: ['approvals:view'],
        },
        component: () => import('@/views/rag/approvals/index.vue'),
      },
    ],
  },
];

export default routes;
