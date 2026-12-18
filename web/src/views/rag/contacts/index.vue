<template>
  <div class="space-y-4">
    <n-alert v-if="!hasAdminKey" type="warning" :bordered="false">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <span>未检测到管理员密钥，管理接口将返回 401。</span>
        <n-button size="tiny" type="primary" secondary @click="goSystemSettings">
          前往系统设置
        </n-button>
      </div>
    </n-alert>

    <n-card title="公网联系表单与 AI 线索" size="small" :bordered="false">
      <template #header-extra>
        <n-space>
          <n-button size="small" :loading="loading" @click="loadData">刷新</n-button>
          <n-button size="small" type="primary" secondary :loading="exporting" @click="handleExport">
            导出 CSV
          </n-button>
        </n-space>
      </template>

      <div class="flex flex-wrap items-center gap-3 mb-3">
        <n-select
          v-model:value="statusFilter"
          :options="statusOptions"
          size="small"
          style="width: 160px"
          @update:value="loadData"
        />
        <n-input v-model:value="keyword" size="small" placeholder="搜索称呼 / 联系方式 / 留言" clearable style="max-width: 280px" />
        <n-tag size="small" type="info">共 {{ filteredItems.length }} 条</n-tag>
        <n-tag v-if="items.filter(i => i.status === 'new').length" size="small" type="warning">
          待处理 {{ items.filter(i => i.status === 'new').length }}
        </n-tag>
      </div>

      <n-data-table
        :columns="columns"
        :data="filteredItems"
        :loading="loading"
        :row-props="rowProps"
        size="small"
        :bordered="false"
        :max-height="560"
      />
    </n-card>

    <n-drawer v-model:show="showDrawer" width="620">
      <n-drawer-content :title="active ? `联系记录 #${active.id}` : '联系记录'">
        <div v-if="active" class="space-y-3 text-xs">
          <n-descriptions bordered :column="2" size="small">
            <n-descriptions-item label="称呼">{{ active.name }}</n-descriptions-item>
            <n-descriptions-item label="联系方式">{{ active.contact }}</n-descriptions-item>
            <n-descriptions-item label="来源">{{ active.source }} · {{ active.language }}</n-descriptions-item>
            <n-descriptions-item label="时间">{{ formatDate(active.created_at) }}</n-descriptions-item>
            <n-descriptions-item label="页面" :span="2">
              <a v-if="active.page_url" :href="active.page_url" target="_blank" rel="noopener noreferrer">
                {{ active.page_url }}
              </a>
              <span v-else>-</span>
            </n-descriptions-item>
            <n-descriptions-item label="AI 分类">{{ active.ai_category || '-' }}</n-descriptions-item>
            <n-descriptions-item label="紧急度">{{ active.ai_urgency || '-' }}</n-descriptions-item>
          </n-descriptions>

          <div>
            <div class="font-semibold text-gray-600 mb-1">留言</div>
            <div class="p-2.5 rounded bg-slate-50 border whitespace-pre-wrap">{{ active.message }}</div>
          </div>

          <div v-if="active.ai_summary">
            <div class="font-semibold text-gray-600 mb-1">AI 摘要</div>
            <div class="p-2.5 rounded bg-blue-50 border border-blue-100">{{ active.ai_summary }}</div>
          </div>

          <div v-if="active.ai_suggested_reply">
            <div class="font-semibold text-gray-600 mb-1">建议回复</div>
            <div class="p-2.5 rounded bg-emerald-50 border border-emerald-100 whitespace-pre-wrap">
              {{ active.ai_suggested_reply }}
            </div>
          </div>

          <div v-if="active.transcript_json?.length">
            <div class="font-semibold text-gray-600 mb-1">最近对话（{{ active.transcript_json.length }}）</div>
            <div class="space-y-1.5 max-h-64 overflow-y-auto">
              <div
                v-for="(item, idx) in active.transcript_json"
                :key="idx"
                class="p-2 rounded border"
                :class="item.role === 'user' ? 'bg-slate-50' : 'bg-white'"
              >
                <div class="font-semibold mb-0.5">{{ item.role === 'user' ? '用户' : '助手' }}</div>
                <div class="whitespace-pre-wrap text-gray-600">{{ item.content }}</div>
              </div>
            </div>
          </div>

          <div class="flex items-center gap-2 pt-2">
            <span class="text-gray-500">更新状态：</span>
            <n-select v-model:value="activeStatus" :options="statusOptions" size="small" style="width: 160px" />
            <n-button size="small" type="primary" :loading="updating" @click="handleUpdateStatus">保存</n-button>
          </div>
        </div>
      </n-drawer-content>
    </n-drawer>
  </div>
</template>

<script setup lang="ts">
  import { computed, h, onActivated, onMounted, ref } from 'vue';
  import { useRouter } from 'vue-router';
  import { NButton, NTag, useMessage, type DataTableColumns } from 'naive-ui';
  import {
    downloadContactRequestsCsv,
    listContactRequests,
    updateContactRequest,
    type ContactRequestItem,
  } from '@/api/rag';

  const message = useMessage();
  const router = useRouter();
  const loading = ref(false);
  const exporting = ref(false);
  const updating = ref(false);
  const items = ref<ContactRequestItem[]>([]);
  const statusFilter = ref<string>('');
  const keyword = ref('');
  const showDrawer = ref(false);
  const active = ref<ContactRequestItem | null>(null);
  const activeStatus = ref<ContactRequestItem['status']>('new');

  const hasAdminKey = ref(false);

  function refreshCredentialState() {
    try {
      hasAdminKey.value = Boolean(localStorage.getItem('huida_admin_key'));
    } catch {
      hasAdminKey.value = false;
    }
  }

  const statusOptions = [
    { label: '全部状态', value: '' },
    { label: '待处理', value: 'new' },
    { label: '已分诊', value: 'triaged' },
    { label: '跟进中', value: 'in_progress' },
    { label: '已回复', value: 'replied' },
    { label: '已关闭', value: 'closed' },
  ];

  const statusMeta: Record<string, { label: string; type: 'default' | 'info' | 'warning' | 'success' }> = {
    new: { label: '待处理', type: 'warning' },
    triaged: { label: '已分诊', type: 'info' },
    in_progress: { label: '跟进中', type: 'info' },
    replied: { label: '已回复', type: 'success' },
    closed: { label: '已关闭', type: 'default' },
  };

  const filteredItems = computed(() => {
    const term = keyword.value.trim().toLowerCase();
    if (!term) return items.value;
    return items.value.filter(item =>
      [item.name, item.contact, item.message, item.ai_summary]
        .filter(Boolean)
        .some(value => String(value).toLowerCase().includes(term)),
    );
  });

  const columns: DataTableColumns<ContactRequestItem> = [
    { title: 'ID', key: 'id', width: 70 },
    { title: '称呼', key: 'name', width: 110 },
    { title: '联系方式', key: 'contact', width: 160 },
    {
      title: '分类',
      key: 'ai_category',
      width: 100,
      render: row => row.ai_category || '-',
    },
    {
      title: '紧急度',
      key: 'ai_urgency',
      width: 90,
      render: row => row.ai_urgency || '-',
    },
    {
      title: '留言 / AI 摘要',
      key: 'message',
      render: row => row.ai_summary || row.message,
    },
    {
      title: '状态',
      key: 'status',
      width: 100,
      render: row => {
        const meta = statusMeta[row.status] || { label: row.status, type: 'default' as const };
        return h(NTag, { size: 'small', type: meta.type }, { default: () => meta.label });
      },
    },
    {
      title: '时间',
      key: 'created_at',
      width: 160,
      render: row => formatDate(row.created_at),
    },
    {
      title: '操作',
      key: 'actions',
      width: 80,
      render: row =>
        h(
          NButton,
          {
            size: 'tiny',
            secondary: true,
            onClick: (event: MouseEvent) => {
              event.stopPropagation();
              openDetail(row);
            },
          },
          { default: () => '查看' },
        ),
    },
  ];

  function formatDate(value: string) {
    if (!value) return '-';
    return new Date(value).toLocaleString();
  }

  function rowProps(row: ContactRequestItem) {
    return {
      style: 'cursor: pointer',
      onClick: () => openDetail(row),
    };
  }

  function openDetail(row: ContactRequestItem) {
    active.value = row;
    activeStatus.value = row.status;
    showDrawer.value = true;
  }

  async function loadData() {
    loading.value = true;
    try {
      const res = await listContactRequests({ status: statusFilter.value || undefined, limit: 100 });
      items.value = res.items;
    } catch (error) {
      message.error(error instanceof Error ? error.message : '加载联系记录失败');
    } finally {
      loading.value = false;
    }
  }

  async function handleUpdateStatus() {
    if (!active.value) return;
    updating.value = true;
    try {
      await updateContactRequest(active.value.id, activeStatus.value);
      message.success('状态已更新');
      await loadData();
      const refreshed = items.value.find(item => item.id === active.value?.id);
      if (refreshed) active.value = refreshed;
    } catch (error) {
      message.error(error instanceof Error ? error.message : '更新失败');
    } finally {
      updating.value = false;
    }
  }

  async function handleExport() {
    exporting.value = true;
    try {
      await downloadContactRequestsCsv();
    } catch (error) {
      message.error(error instanceof Error ? error.message : '导出失败');
    } finally {
      exporting.value = false;
    }
  }

  function goSystemSettings() {
    router.push({ name: 'system_settings' });
  }

  onMounted(() => {
    refreshCredentialState();
    loadData();
  });

  onActivated(() => {
    refreshCredentialState();
    loadData();
  });
</script>
