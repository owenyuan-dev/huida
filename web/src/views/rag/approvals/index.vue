<template>
  <div class="space-y-4">
    <!-- 顶部审批控制栏 -->
    <n-card size="small" :bordered="false">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-2">
          <span class="font-semibold text-sm">人工审批工作台（HITL 资金与高危操作复核）</span>
          <n-tag v-if="profile" size="small" type="success" round>
            审批人：{{ profile.username }} · {{ profile.role }}
          </n-tag>
          <n-tag v-else size="small" type="warning" round>
            需管理员或部门主管登录 Java 网关
          </n-tag>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <n-radio-group v-model:value="statusFilter" size="small" @update:value="fetchList">
            <n-radio-button value="pending">待审批</n-radio-button>
            <n-radio-button value="approved">已批准</n-radio-button>
            <n-radio-button value="rejected">已驳回</n-radio-button>
            <n-radio-button value="all">全部</n-radio-button>
          </n-radio-group>
          <n-button size="small" :loading="loading" @click="fetchList">刷新</n-button>
        </div>
      </div>
    </n-card>

    <!-- 错误态（提供一键重试或跳转登录，与空态互斥） -->
    <n-alert v-if="errorMsg" type="error" closable @close="errorMsg = ''">
      <div class="flex items-center justify-between gap-2">
        <span>{{ errorMsg }}</span>
        <div class="flex items-center gap-2">
          <n-button v-if="!profile" size="tiny" type="primary" secondary @click="goCopilotLogin">
            前往副驾驶登录
          </n-button>
          <n-button size="tiny" type="error" secondary @click="fetchList">重新加载</n-button>
        </div>
      </div>
    </n-alert>

    <!-- 审批列表（显式 scroll-x + loading + 互斥空态引导） -->
    <n-card size="small" :bordered="false">
      <n-data-table
        v-if="loading || items.length > 0"
        :columns="columns"
        :data="items"
        :row-key="(row: ApprovalTaskItem) => row.id"
        :loading="loading"
        :scroll-x="1080"
        :pagination="{ pageSize: 15 }"
        :bordered="false"
      />
      <n-empty
        v-else-if="!errorMsg"
        description="当前筛选条件下暂无审批工单"
        class="py-10"
      >
        <template #extra>
          <n-button size="small" type="primary" secondary @click="fetchList">刷新审批列表</n-button>
        </template>
      </n-empty>
    </n-card>

    <!-- 审批详情与复核抽屉 -->
    <n-drawer v-model:show="showDrawer" width="560">
      <n-drawer-content :title="activeTask ? `审批复核 #${activeTask.id}` : '审批复核'">
        <div v-if="activeTask" class="space-y-4">
          <n-descriptions bordered :column="2" size="small">
            <n-descriptions-item label="审批单号">
              <span class="tabular-nums">#{{ activeTask.id }}</span>
            </n-descriptions-item>
            <n-descriptions-item label="当前状态">
              <n-tag size="small" :type="statusTagType(activeTask.status)">
                {{ statusText(activeTask.status) }}
              </n-tag>
            </n-descriptions-item>
            <n-descriptions-item label="归属部门">
              <n-tag size="small" type="info">{{ activeTask.departmentCode }}</n-tag>
            </n-descriptions-item>
            <n-descriptions-item label="涉及金额">
              <span class="font-semibold text-base tabular-nums">¥{{ activeTask.amount }}</span>
            </n-descriptions-item>
            <n-descriptions-item label="目标订单">{{ activeTask.targetRef }}</n-descriptions-item>
            <n-descriptions-item label="发起员工">{{ activeTask.requester }}</n-descriptions-item>
            <n-descriptions-item label="关联会话" :span="2">
              <code class="text-xs">{{ activeTask.threadId }}</code>
            </n-descriptions-item>
            <n-descriptions-item label="申请理由" :span="2">
              {{ activeTask.reason || '无' }}
            </n-descriptions-item>
          </n-descriptions>

          <!-- 高亮展示 RAG 售后制度依据 -->
          <div class="policy-card">
            <div class="text-xs font-semibold mb-1">RAG 检索命中的企业制度依据</div>
            <div class="text-xs leading-relaxed whitespace-pre-wrap">
              {{ activeTask.policyCitation || '该单据由直接退款流程发起，未附带制度摘录。' }}
            </div>
          </div>

          <template v-if="activeTask.status === 'pending'">
            <n-form label-placement="top">
              <n-form-item label="审批意见（将写入合规审计日志并同步至员工对话终态）">
                <n-input
                  v-model:value="reviewComment"
                  type="textarea"
                  :rows="3"
                  placeholder="例如：核实符合 7 天售后退货规范，同意退款"
                />
              </n-form-item>
            </n-form>
            <div class="flex items-center justify-end gap-2">
              <n-button
                type="error"
                secondary
                :loading="submitting"
                @click="confirmDecision('rejected')"
              >
                驳回申请
              </n-button>
              <n-button
                type="primary"
                :loading="submitting"
                @click="confirmDecision('approved')"
              >
                批准退款并恢复会话
              </n-button>
            </div>
          </template>

          <template v-else>
            <n-descriptions bordered :column="1" size="small">
              <n-descriptions-item label="审批人">{{ activeTask.reviewer || '-' }}</n-descriptions-item>
              <n-descriptions-item label="审批意见">{{ activeTask.reviewComment || '-' }}</n-descriptions-item>
              <n-descriptions-item label="处理时间">{{ activeTask.resolvedAt || '-' }}</n-descriptions-item>
            </n-descriptions>
            <div class="flex justify-end">
              <n-button size="small" secondary :loading="retrying" @click="handleRetryResume">
                重放 Agent 会话恢复（幂等补偿）
              </n-button>
            </div>
          </template>

          <n-alert v-if="lastResumeAnswer" type="info" title="Agent 会话终态回复">
            <div class="whitespace-pre-wrap text-xs">{{ lastResumeAnswer }}</div>
          </n-alert>
        </div>
      </n-drawer-content>
    </n-drawer>
  </div>
</template>

<script setup lang="ts">
  import { h, onActivated, onBeforeUnmount, onMounted, ref } from 'vue';
  import { useRouter } from 'vue-router';
  import { NButton, NTag, useDialog, useMessage, type DataTableColumns } from 'naive-ui';
  import {
    getStoredGatewayProfile,
    listApprovals,
    resolveApproval,
    retryResumeApproval,
    type ApprovalTaskItem,
    type GatewayUserProfile,
  } from '@/api/agent';

  const router = useRouter();
  const message = useMessage();
  const dialog = useDialog();

  const profile = ref<GatewayUserProfile | null>(getStoredGatewayProfile());
  const statusFilter = ref<'pending' | 'approved' | 'rejected' | 'all'>('pending');
  const items = ref<ApprovalTaskItem[]>([]);
  const loading = ref(false);
  const errorMsg = ref('');
  let listAbort: AbortController | null = null;
  let fetchSeq = 0;

  const showDrawer = ref(false);
  const activeTask = ref<ApprovalTaskItem | null>(null);
  const reviewComment = ref('');
  const submitting = ref(false);
  const retrying = ref(false);
  const lastResumeAnswer = ref('');

  function statusTagType(status: ApprovalTaskItem['status']): 'warning' | 'success' | 'error' {
    if (status === 'approved') return 'success';
    if (status === 'rejected') return 'error';
    return 'warning';
  }

  function statusText(status: ApprovalTaskItem['status']): string {
    if (status === 'approved') return '已批准';
    if (status === 'rejected') return '已驳回';
    return '待审批';
  }

  const columns: DataTableColumns<ApprovalTaskItem> = [
    { title: '单号', key: 'id', width: 76 },
    {
      title: '部门',
      key: 'departmentCode',
      width: 110,
      render: (row) => h(NTag, { size: 'small', type: 'info' }, () => row.departmentCode),
    },
    { title: '目标订单', key: 'targetRef', width: 175 },
    {
      title: '金额',
      key: 'amount',
      width: 100,
      render: (row) => h('span', { class: 'font-semibold tabular-nums' }, `¥${row.amount}`),
    },
    { title: '申请理由', key: 'reason', ellipsis: { tooltip: true } },
    { title: '发起人', key: 'requester', width: 110 },
    {
      title: '状态',
      key: 'status',
      width: 96,
      render: (row) => h(NTag, { size: 'small', type: statusTagType(row.status) }, () => statusText(row.status)),
    },
    {
      title: '操作',
      key: 'actions',
      width: 120,
      fixed: 'right',
      render: (row) =>
        h(
          NButton,
          {
            size: 'tiny',
            type: row.status === 'pending' ? 'primary' : 'default',
            secondary: true,
            onClick: () => openReview(row),
          },
          () => (row.status === 'pending' ? '审核处理' : '查看详情')
        ),
    },
  ];

  function goCopilotLogin() {
    router.push('/agent/copilot');
  }

  async function fetchList() {
    profile.value = getStoredGatewayProfile();
    if (!profile.value) {
      items.value = [];
      errorMsg.value = '请先登录企业管理员或部门主管账号（Java 网关 JWT）后查看审批工作台';
      return;
    }
    if (listAbort) {
      listAbort.abort();
    }
    const controller = new AbortController();
    listAbort = controller;
    const seq = ++fetchSeq;
    loading.value = true;
    errorMsg.value = '';
    try {
      const res = await listApprovals(statusFilter.value, 50, controller.signal);
      if (seq !== fetchSeq) return;
      items.value = res.items;
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'AbortError') return;
      if (seq !== fetchSeq) return;
      profile.value = getStoredGatewayProfile();
      errorMsg.value = err instanceof Error ? err.message : '加载审批列表失败，请先在副驾驶页面登录主管/管理员账号';
      items.value = [];
    } finally {
      if (seq === fetchSeq) {
        loading.value = false;
      }
      if (listAbort === controller) {
        listAbort = null;
      }
    }
  }

  function openReview(task: ApprovalTaskItem) {
    activeTask.value = task;
    reviewComment.value = '';
    lastResumeAnswer.value = '';
    showDrawer.value = true;
  }

  function confirmDecision(decision: 'approved' | 'rejected') {
    if (!activeTask.value) return;
    const task = activeTask.value;
    const actionLabel = decision === 'approved' ? '批准退款' : '驳回申请';
    dialog.warning({
      title: `二次确认：${actionLabel}`,
      content: `即将对订单 ${task.targetRef}（¥${task.amount}）执行“${actionLabel}”。Java 网关将先在数据库短事务内落定订单状态，再恢复 LangGraph 对话。`,
      positiveText: `确认${actionLabel}`,
      negativeText: '取消',
      onPositiveClick: async () => {
        submitting.value = true;
        try {
          const res = await resolveApproval(task.id, decision, reviewComment.value.trim());
          activeTask.value = res.approval;
          lastResumeAnswer.value = res.agent_resume?.final_answer || res.agent_resume?.message || '';
          if (res.agent_resume?.degraded) {
            message.warning('订单状态已落库，Agent 会话恢复已降级，可点击下方按钮重放补偿');
          } else {
            message.success(`审批单 #${task.id} 处理完成`);
          }
          await fetchList();
        } catch (err: unknown) {
          message.error(err instanceof Error ? err.message : '审批提交失败');
        } finally {
          submitting.value = false;
        }
      },
    });
  }

  async function handleRetryResume() {
    if (!activeTask.value) return;
    retrying.value = true;
    try {
      const res = await retryResumeApproval(activeTask.value.id);
      lastResumeAnswer.value = res.agent_resume?.final_answer || res.agent_resume?.message || '已触发幂等重放';
      message.success('已完成 Agent 会话恢复补偿');
    } catch (err: unknown) {
      message.error(err instanceof Error ? err.message : '补偿重放失败');
    } finally {
      retrying.value = false;
    }
  }

  onMounted(() => {
    fetchList();
  });

  onActivated(() => {
    fetchList();
  });

  onBeforeUnmount(() => {
    if (listAbort) {
      listAbort.abort();
      listAbort = null;
    }
  });
</script>

<style scoped>
  .policy-card {
    padding: 12px;
    border-radius: 8px;
    border-left: 3px solid #2563eb;
    background: rgba(37, 99, 235, 0.06);
  }

  .tabular-nums {
    font-variant-numeric: tabular-nums;
  }
</style>
