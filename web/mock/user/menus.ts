import { defineMock } from '@alova/mock';
import { resultSuccess } from '../_util';

const menusList = [
  {
    path: '/rag',
    name: 'RagRoot',
    component: 'LAYOUT',
    redirect: '/rag/chat',
    meta: { icon: 'ChatbubbleEllipsesOutline', title: '智能问答' },
    children: [
      { path: 'chat', name: 'rag_chat', component: '/rag/chat/index', meta: { title: '智能问答' } },
      { path: 'knowledge', name: 'rag_knowledge', component: '/rag/knowledge/index', meta: { title: '知识库管理' } },
      { path: 'debug', name: 'rag_debug', component: '/rag/debug/index', meta: { title: '检索调试' } },
      { path: 'evaluation', name: 'rag_evaluation', component: '/rag/evaluation/index', meta: { title: '评测监控' } },
      { path: 'agent', name: 'rag_agent', component: '/rag/agent/index', meta: { title: '业务副驾驶' } },
      { path: 'approvals', name: 'rag_approvals', component: '/rag/approvals/index', meta: { title: '人工审批' } },
    ],
  },
];

export default defineMock({
  '/api/menus': () => resultSuccess(menusList),
});
