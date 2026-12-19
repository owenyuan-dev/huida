<template>
  <div class="agent-copilot-page">
    <!-- 顶部身份与权限上下文栏 -->
    <n-card size="small" :bordered="false" class="mb-3">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-2">
          <span class="font-semibold text-sm">Huida 企业副驾驶</span>
          <n-tag :type="profile ? 'success' : 'warning'" size="small" round>
            {{ profile ? `${profile.username} · ${profile.role}` : '开发直连模式（未登录网关）' }}
          </n-tag>
          <template v-if="profile">
            <n-tag
              v-for="dept in profile.allowed_departments"
              :key="dept"
              size="small"
              type="info"
            >
              部门: {{ dept }}
            </n-tag>
            <n-tag
              size="small"
              :type="profile.max_security_level >= 3 ? 'error' : profile.max_security_level === 2 ? 'warning' : 'default'"
            >
              最高密级: L{{ profile.max_security_level }}
            </n-tag>
          </template>
          <n-select
            v-model:value="selectedKbIds"
            multiple
            clearable
            size="small"
            style="min-width: 200px"
            placeholder="限定知识库（默认按部门全量）"
            :options="kbOptions"
          />
        </div>

        <div class="flex items-center gap-2">
          <n-button size="small" secondary @click="showAuthModal = true">
            {{ profile ? '切换内网身份' : '登录企业网关' }}
          </n-button>
          <n-button
            v-if="profile?.can_approve"
            size="small"
            type="primary"
            secondary
            @click="goApprovals"
          >
            审批工作台
          </n-button>
          <n-button size="small" secondary @click="resetThread">新会话</n-button>
        </div>
      </div>
    </n-card>

    <!-- 错误提示条（保留用户输入、支持一键重试） -->
    <n-alert
      v-if="lastError"
      type="error"
      closable
      class="mb-3"
      @close="lastError = ''"
    >
      <div class="flex items-center justify-between gap-2">
        <span>{{ lastError }}</span>
        <n-button v-if="lastFailedQuery" size="tiny" type="error" secondary @click="retryLastQuery">
          重试上次提问
        </n-button>
      </div>
    </n-alert>

    <!-- 主工作区：左侧流式对话 + 右侧执行轨迹与数据面板 -->
    <div class="copilot-grid">
      <n-card
        :bordered="false"
        class="chat-pane"
        content-style="display:flex;flex-direction:column;height:100%;padding:16px;"
      >
        <div ref="scrollContainer" class="message-scroll">
          <!-- 空态引导 -->
          <div v-if="messages.length === 0" class="empty-guide">
            <h3 class="text-base font-semibold mb-1">多智能体企业内网副驾驶（RAG + Safe Text2SQL + MCP HITL）</h3>
            <p class="text-xs text-gray-500 mb-4">
              权限由 Java 网关按当前员工角色派生并强制下推，大额（≥ ¥200）退款将自动挂起进入人工审批闭环。
            </p>
            <div class="flex flex-wrap justify-center gap-2">
              <n-button
                v-for="prompt in quickPrompts"
                :key="prompt.label"
                size="small"
                secondary
                type="primary"
                @click="askPrompt(prompt.query)"
              >
                {{ prompt.label }}
              </n-button>
            </div>
          </div>

          <!-- 消息列表 -->
          <div
            v-for="msg in messages"
            :key="msg.id"
            class="msg-row"
            :class="msg.role === 'user' ? 'is-user' : 'is-assistant'"
          >
            <div class="msg-bubble">
              <div class="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                <span class="text-xs font-semibold opacity-75">
                  {{ msg.role === 'user' ? '提问' : 'Huida 副驾驶' }}
                </span>
                <div class="flex flex-wrap items-center gap-1.5">
                  <n-tag v-if="msg.intent" size="tiny" type="info">
                    {{ intentLabel(msg.intent) }}
                  </n-tag>
                  <n-tag v-if="msg.sqlResult?.blocked" size="tiny" type="error">
                    SQL 守卫已拦截
                  </n-tag>
                  <n-tag v-if="msg.latencyMs != null" size="tiny" :bordered="false" class="tabular-nums">
                    {{ msg.latencyMs }} ms
                  </n-tag>
                </div>
              </div>

              <!-- 实时执行步骤指示 -->
              <div v-if="msg.streaming" class="step-strip mb-2">
                <n-spin size="small" />
                <span class="text-xs ml-2">{{ msg.statusLabel || '正在协同执行...' }}</span>
              </div>

              <!-- 回复正文 -->
              <div class="answer-text">
                {{
                  msg.content ||
                  (msg.streaming
                    ? ''
                    : msg.approval
                      ? '已核对企业制度并提交待审批工单，请通过下方审批卡片或审批工作台复核后继续：'
                      : '（无文本输出）')
                }}
              </div>

              <!-- 内联 HITL 人工审批卡片 -->
              <div v-if="msg.approval" class="hitl-banner mt-3">
                <div class="flex items-center justify-between gap-2 mb-1">
                  <span class="font-semibold text-xs">需人工审批（HITL 挂起）</span>
                  <n-tag size="tiny" type="warning" class="tabular-nums">
                    审批单 #{{ msg.approval.approval_id }}
                  </n-tag>
                </div>
                <div class="text-xs text-gray-600 space-y-1">
                  <div v-if="msg.approval.order_no">
                    目标订单：<b>{{ msg.approval.order_no }}</b>
                    <span v-if="msg.approval.amount != null" class="tabular-nums">
                      （金额 ¥{{ msg.approval.amount }}）
                    </span>
                  </div>
                  <div v-if="msg.approval.policy_citation" class="policy-quote">
                    制度依据：{{ msg.approval.policy_citation }}
                  </div>
                </div>
                <div class="flex flex-wrap items-center gap-2 mt-2">
                  <n-button size="tiny" type="primary" @click="goApprovals">
                    前往审批工作台处理
                  </n-button>
                  <template v-if="profile?.can_approve && !msg.approvalResolved">
                    <n-button
                      size="tiny"
                      type="success"
                      secondary
                      :loading="resolvingId === msg.approval.approval_id"
                      @click="handleInlineResolve(msg, 'approved')"
                    >
                      快速批准
                    </n-button>
                    <n-button
                      size="tiny"
                      type="error"
                      secondary
                      :loading="resolvingId === msg.approval.approval_id"
                      @click="handleInlineResolve(msg, 'rejected')"
                    >
                      快速驳回
                    </n-button>
                  </template>
                  <n-tag v-if="msg.approvalResolved" size="tiny" type="success">
                    已完成审批：{{ msg.approvalResolved }}
                  </n-tag>
                  <span v-else class="text-xs text-gray-500">
                    等待主管审批后自动回显最终答复（每 3 秒轮询）
                  </span>
                </div>
              </div>

              <!-- 底部溯源/数据快速查看入口 -->
              <div
                v-if="msg.role === 'assistant' && !msg.streaming && (msg.citations.length > 0 || msg.sqlResult)"
                class="flex flex-wrap items-center gap-2 mt-2 pt-2 border-t border-gray-200/60"
              >
                <n-button
                  v-if="msg.citations.length > 0"
                  size="tiny"
                  secondary
                  type="info"
                  @click="selectInspectMessage(msg, 'citations')"
                >
                  查看 {{ msg.citations.length }} 条制度引用
                </n-button>
                <n-button
                  v-if="msg.sqlResult"
                  size="tiny"
                  secondary
                  type="primary"
                  @click="selectInspectMessage(msg, 'sql')"
                >
                  查看 SQL 与数据图表
                </n-button>
              </div>
            </div>
          </div>
        </div>

        <!-- 底部输入栏 -->
        <div class="composer-bar">
          <n-input
            v-model:value="queryInput"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 4 }"
            placeholder="输入业务问题（支持制度问答、部门数据分析、订单/库存查询与售后退款）..."
            @keydown.enter.exact.prevent="handleSend"
          />
          <div class="flex items-center justify-between mt-2">
            <span class="text-xs text-gray-400 tabular-nums">
              会话线程：{{ threadId || '自动分配' }}
            </span>
            <div class="flex items-center gap-2">
              <n-button v-if="streaming" size="small" type="warning" secondary @click="abortStream">
                停止生成
              </n-button>
              <n-button
                size="small"
                type="primary"
                :loading="streaming"
                :disabled="!queryInput.trim()"
                @click="handleSend"
              >
                发送
              </n-button>
            </div>
          </div>
        </div>
      </n-card>

      <!-- 右侧检验面板：SQL/图表 + 制度溯源 -->
      <n-card size="small" :bordered="false" class="inspect-pane" title="执行证据与数据洞察">
        <div v-if="!inspectedMsg" class="text-xs text-gray-400 py-8 text-center">
          发送提问后，此处实时呈现只读 SQL、聚合图表与密级过滤后的文档引用原文。
        </div>

        <n-tabs v-else v-model:value="activeInspectTab" type="line" size="small">
          <n-tab-pane name="sql" tab="SQL 与图表">
            <div v-if="!inspectedMsg.sqlResult" class="text-xs text-gray-400 py-6 text-center">
              本轮对话未调用 Text2SQL 分析引擎。
            </div>
            <div v-else class="space-y-3">
              <div>
                <div class="text-xs text-gray-500 mb-1">安全改写后的只读 SQL（已强制注入部门边界）</div>
                <pre class="sql-code">{{ inspectedMsg.sqlResult.sql || '（SQL 守卫已拦截，未执行）' }}</pre>
              </div>
              <n-alert v-if="inspectedMsg.sqlResult.error" type="warning" size="small">
                {{ inspectedMsg.sqlResult.error }}
              </n-alert>
              <div
                v-show="hasChartData"
                ref="chartEl"
                class="chart-box"
              />
              <n-data-table
                v-if="inspectedMsg.sqlResult.rows.length > 0"
                size="small"
                :columns="sqlTableColumns"
                :data="inspectedMsg.sqlResult.rows"
                :max-height="220"
                :scroll-x="460"
              />
            </div>
          </n-tab-pane>

          <n-tab-pane name="citations" :tab="`制度溯源 (${inspectedMsg.citations.length})`">
            <div v-if="inspectedMsg.citations.length === 0" class="text-xs text-gray-400 py-6 text-center">
              本轮无文档引用片段。
            </div>
            <div v-else class="space-y-2.5">
              <div
                v-for="cit in inspectedMsg.citations"
                :key="`${cit.doc_id}-${cit.chunk_id}`"
                class="citation-item"
              >
                <div class="flex items-center justify-between gap-2 mb-1">
                  <span class="text-xs font-semibold">[{{ cit.ref_index }}] {{ cit.filename }}</span>
                  <n-tag size="tiny" type="info">第 {{ cit.page_no }} 页</n-tag>
                </div>
                <p class="text-xs text-gray-600 whitespace-pre-wrap">{{ cit.snippet }}</p>
              </div>
            </div>
          </n-tab-pane>
        </n-tabs>
      </n-card>
    </div>

    <!-- 企业内网身份登录弹窗 -->
    <n-modal v-model:show="showAuthModal" preset="dialog" title="企业内网身份登录（Java 网关 JWT）">
      <n-form label-placement="top" class="mt-3">
        <n-form-item v-if="demoAccounts.length" label="快捷演示账号（仅开发环境）">
          <div class="flex flex-wrap gap-1.5">
            <n-button
              v-for="account in demoAccounts"
              :key="account.username"
              size="tiny"
              secondary
              @click="fillAccount(account.username, account.password)"
            >
              {{ account.label }}
            </n-button>
          </div>
        </n-form-item>
        <n-form-item label="账号">
          <n-input v-model:value="loginForm.username" placeholder="例如：ops_manager" />
        </n-form-item>
        <n-form-item label="密码">
          <n-input v-model:value="loginForm.password" type="password" show-password-on="click" />
        </n-form-item>
      </n-form>
      <template #action>
        <n-button v-if="profile" secondary @click="handleLogout">退出登录</n-button>
        <n-button @click="showAuthModal = false">取消</n-button>
        <n-button type="primary" :loading="loggingIn" @click="handleLogin">登录</n-button>
      </template>
    </n-modal>
  </div>
</template>

<script setup lang="ts">
  import { computed, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, reactive, ref, watch } from 'vue';
  import { useRouter } from 'vue-router';
  import { useDialog, useMessage, type DataTableColumns } from 'naive-ui';
  import * as echarts from 'echarts';
  import { listKbs, type CitationItem, type KnowledgeBaseItem } from '@/api/rag';
  import { useUserStore } from '@/store/modules/user';
  import {
    getAgentThreadStatus,
    getStoredGatewayProfile,
    loginGateway,
    resolveApproval,
    streamAgentCopilot,
    type AgentApprovalRequiredEvent,
    type AgentSqlResultEvent,
    type GatewayUserProfile,
  } from '@/api/agent';

  interface CopilotMessage {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    streaming: boolean;
    statusLabel: string;
    intent: string;
    citations: CitationItem[];
    sqlResult: AgentSqlResultEvent | null;
    approval: AgentApprovalRequiredEvent | null;
    approvalResolved: string;
    approvalFinalApplied: boolean;
    latencyMs: number | null;
  }

  const isDev = import.meta.env.DEV;
  const demoAccounts = isDev
    ? [
        { username: 'admin', password: '123456', label: '管理员 (L3/*)' },
        { username: 'ops_manager', password: '123456', label: '运营主管 (L2/ops)' },
        { username: 'rd_user', password: '123456', label: '研发员工 (L2/rd)' },
        { username: 'staff', password: '123456', label: '普通员工 (L1/public)' },
      ]
    : [];
  const router = useRouter();
  const message = useMessage();
  const dialog = useDialog();
  const userStore = useUserStore();

  const profile = ref<GatewayUserProfile | null>(getStoredGatewayProfile());
  const kbs = ref<KnowledgeBaseItem[]>([]);
  const selectedKbIds = ref<number[]>([]);
  const messages = ref<CopilotMessage[]>([]);
  const inspectedMsg = ref<CopilotMessage | null>(null);
  const activeInspectTab = ref<'sql' | 'citations'>('sql');
  const queryInput = ref('');
  const threadId = ref('');
  const streaming = ref(false);
  const lastError = ref('');
  const lastFailedQuery = ref('');
  const resolvingId = ref('');

  const showAuthModal = ref(false);
  const loggingIn = ref(false);
  const loginForm = reactive({ username: 'ops_manager', password: '' });

  const scrollContainer = ref<HTMLElement | null>(null);
  const chartEl = ref<HTMLElement | null>(null);
  let chartInstance: echarts.ECharts | null = null;
  let chartResizeObserver: ResizeObserver | null = null;
  let activeAbort: AbortController | null = null;
  let approvalPollTimer: number | null = null;

  const kbOptions = computed(() => {
    const allowed = profile.value?.allowed_departments;
    const isAdmin = !allowed || allowed.includes('*');
    return kbs.value
      .filter((kb) => isAdmin || allowed.includes(kb.department_code) || kb.department_code === 'public' || kb.department_code === 'default')
      .map((kb) => ({ label: `${kb.name} (${kb.department_code})`, value: kb.id }));
  });

  const quickPrompts = [
    { label: '查售后退款制度', query: '公司的售后退款制度对大额退款审批有什么要求？' },
    { label: '渠道销售额柱状图', query: '统计各渠道最近两周的销售额和订单数，用柱状图展示' },
    { label: '查订单详情', query: '查询订单 ORD-20261201-001 的详细信息' },
    { label: '触发大额退款 HITL', query: '查一下订单 ORD-20261205-003，对照售后退款制度判断是否可退，符合就发起退款（客户买错了）' },
  ];

  const hasChartData = computed(() => {
    const spec = inspectedMsg.value?.sqlResult?.chart_spec;
    if (!spec?.categories?.length) return false;
    const hasSeries = Array.isArray(spec.series) && spec.series.some((s) => Array.isArray(s.data) && s.data.length > 0);
    const hasValues = Array.isArray(spec.values) && spec.values.length > 0;
    return hasSeries || hasValues;
  });

  const sqlTableColumns = computed<DataTableColumns<Record<string, string | number | boolean | null>>>(() => {
    const rows = inspectedMsg.value?.sqlResult?.rows || [];
    if (!rows.length) return [];
    return Object.keys(rows[0]).map((key) => ({
      title: key,
      key,
      ellipsis: { tooltip: true },
    }));
  });

  function intentLabel(intent: string): string {
    const map: Record<string, string> = {
      rag_kb: '知识库溯源',
      analytics_sql: '安全 Text2SQL',
      ops_mcp: '业务工具 MCP',
      hybrid_workflow: '制度 + 审批协同',
    };
    return map[intent] || intent;
  }

  function scrollBottom() {
    nextTick(() => {
      if (scrollContainer.value) {
        scrollContainer.value.scrollTop = scrollContainer.value.scrollHeight;
      }
    });
  }

  function disposeChart() {
    if (chartResizeObserver) {
      chartResizeObserver.disconnect();
      chartResizeObserver = null;
    }
    if (chartInstance) {
      chartInstance.dispose();
      chartInstance = null;
    }
  }

  function renderChart() {
    if (!hasChartData.value || !chartEl.value) {
      return;
    }
    const spec = inspectedMsg.value?.sqlResult?.chart_spec;
    if (!spec?.categories?.length) return;
    if (chartInstance && chartInstance.getDom() !== chartEl.value) {
      disposeChart();
    }
    if (!chartInstance) {
      chartInstance = echarts.init(chartEl.value);
      if (typeof ResizeObserver !== 'undefined') {
        chartResizeObserver = new ResizeObserver(() => {
          chartInstance?.resize();
        });
        chartResizeObserver.observe(chartEl.value);
      }
    }
    const palette = ['#2563eb', '#0d9488', '#d97706', '#dc2626'];
    const seriesList =
      Array.isArray(spec.series) && spec.series.length > 0
        ? spec.series.map((item, idx) => ({
            name: item.name,
            type: spec.type === 'line' ? 'line' : 'bar',
            data: item.data,
            itemStyle: { color: palette[idx % palette.length], borderRadius: spec.type === 'line' ? 0 : [4, 4, 0, 0] },
          }))
        : [
            {
              name: spec.y_field || '数值',
              type: spec.type === 'line' ? 'line' : 'bar',
              data: spec.values || [],
              itemStyle: { color: '#2563eb', borderRadius: spec.type === 'line' ? 0 : [4, 4, 0, 0] },
            },
          ];

    chartInstance.setOption(
      {
        title: { text: spec.title || '数据分析结果', textStyle: { fontSize: 13 } },
        tooltip: { trigger: 'axis' },
        legend: seriesList.length > 1 ? { top: 24 } : undefined,
        grid: { left: 48, right: 16, top: seriesList.length > 1 ? 52 : 38, bottom: 32 },
        xAxis: { type: 'category', data: spec.categories },
        yAxis: { type: 'value' },
        series: seriesList,
      },
      true
    );
    chartInstance.resize();
  }

  watch(chartEl, (el) => {
    if (!el) {
      disposeChart();
    } else if (hasChartData.value) {
      nextTick(() => renderChart());
    }
  });

  watch(
    () => [inspectedMsg.value?.id, inspectedMsg.value?.sqlResult],
    () => {
      nextTick(() => renderChart());
    }
  );

  function selectInspectMessage(msg: CopilotMessage, tab?: 'sql' | 'citations') {
    inspectedMsg.value = msg;
    if (tab) {
      activeInspectTab.value = tab;
    } else if (!msg.sqlResult && msg.citations.length > 0) {
      activeInspectTab.value = 'citations';
    } else {
      activeInspectTab.value = 'sql';
    }
    nextTick(() => renderChart());
  }

  function askPrompt(query: string) {
    queryInput.value = query;
    handleSend();
  }

  function retryLastQuery() {
    if (!lastFailedQuery.value) return;
    queryInput.value = lastFailedQuery.value;
    handleSend();
  }

  function stopApprovalPolling() {
    if (approvalPollTimer != null) {
      window.clearTimeout(approvalPollTimer);
      approvalPollTimer = null;
    }
  }

  function applyThreadFinalAnswer(msg: CopilotMessage, status: Awaited<ReturnType<typeof getAgentThreadStatus>>) {
    if (!status) return;
    if (status.approval_decision === 'approved') {
      msg.approvalResolved = '已批准';
    } else if (status.approval_decision === 'rejected') {
      msg.approvalResolved = '已驳回';
    } else if (status.status === 'completed') {
      msg.approvalResolved = '已处理';
    }
    const answer = status.final_answer || '';
    if (answer && !msg.approvalFinalApplied && !msg.content.includes(answer)) {
      msg.content = msg.content ? `${msg.content}\n\n${answer}` : answer;
      msg.approvalFinalApplied = true;
    }
    if (status.status === 'completed') {
      msg.streaming = false;
      msg.statusLabel = '';
      scrollBottom();
    }
  }

  function startApprovalPolling(msg: CopilotMessage) {
    stopApprovalPolling();
    const thread = msg.approval?.thread_id || threadId.value;
    if (!thread || !getStoredGatewayProfile()) return;
    let attempts = 0;

    const tick = async () => {
      attempts += 1;
      try {
        const status = await getAgentThreadStatus(thread);
        if (status) {
          applyThreadFinalAnswer(msg, status);
          if (status.status === 'completed' || status.status === 'forbidden') {
            stopApprovalPolling();
            return;
          }
          msg.statusLabel = '等待主管审批，结果将自动回显...';
        }
      } catch {
        // 轮询失败保持静默，下一轮继续；不覆盖当前回答
      }
      if (attempts >= 100) {
        stopApprovalPolling();
        return;
      }
      approvalPollTimer = window.setTimeout(tick, 3000);
    };

    approvalPollTimer = window.setTimeout(tick, 1500);
  }

  function abortStream() {
    if (activeAbort) {
      activeAbort.abort();
      activeAbort = null;
    }
    streaming.value = false;
  }

  function resetThread() {
    abortStream();
    stopApprovalPolling();
    messages.value = [];
    inspectedMsg.value = null;
    threadId.value = '';
    lastError.value = '';
    lastFailedQuery.value = '';
  }

  function goApprovals() {
    router.push('/agent/approvals');
  }

  function fillAccount(username: string, password: string) {
    loginForm.username = username;
    loginForm.password = password;
  }

  async function handleLogin() {
    if (!loginForm.username.trim() || !loginForm.password) {
      message.warning('请输入账号与密码');
      return;
    }
    loggingIn.value = true;
    try {
      const res = await loginGateway(loginForm.username.trim(), loginForm.password);
      userStore.applyGatewaySession(res.token, res.user);
      profile.value = res.user;
      showAuthModal.value = false;
      message.success(`已切换为 ${res.user.username}（${res.user.role}）`);
      window.location.reload();
    } catch (err: unknown) {
      message.error(err instanceof Error ? err.message : '登录失败');
    } finally {
      loggingIn.value = false;
    }
  }

  async function handleLogout() {
    await userStore.logout();
    window.location.href = '/login';
  }

  async function handleSend() {
    const q = queryInput.value.trim();
    if (!q || streaming.value) return;

    lastError.value = '';
    lastFailedQuery.value = '';
    queryInput.value = '';

    messages.value.push({
      id: `u-${Date.now()}`,
      role: 'user',
      content: q,
      streaming: false,
      statusLabel: '',
      intent: '',
      citations: [],
      sqlResult: null,
      approval: null,
      approvalResolved: '',
      approvalFinalApplied: false,
      latencyMs: null,
    });

    const assistantMsg = reactive<CopilotMessage>({
      id: `a-${Date.now() + 1}`,
      role: 'assistant',
      content: '',
      streaming: true,
      statusLabel: '正在分析问题意图...',
      intent: '',
      citations: [],
      sqlResult: null,
      approval: null,
      approvalResolved: '',
      approvalFinalApplied: false,
      latencyMs: null,
    });
    messages.value.push(assistantMsg);
    inspectedMsg.value = assistantMsg;
    scrollBottom();

    streaming.value = true;
    const controller = new AbortController();
    activeAbort = controller;

    try {
      await streamAgentCopilot(
        {
          query: q,
          thread_id: threadId.value || undefined,
          kb_ids: selectedKbIds.value.length ? selectedKbIds.value : null,
        },
        {
          onStep: (data) => {
            assistantMsg.statusLabel = data.label;
            if (data.thread_id) threadId.value = data.thread_id;
          },
          onIntent: (data) => {
            assistantMsg.intent = data.intent;
            assistantMsg.statusLabel = `已路由至 ${intentLabel(data.intent)}...`;
          },
          onCitations: (data) => {
            assistantMsg.citations = data.citations || [];
            if (!assistantMsg.sqlResult && assistantMsg.citations.length > 0) {
              activeInspectTab.value = 'citations';
            }
          },
          onSqlResult: (data) => {
            assistantMsg.sqlResult = data;
            activeInspectTab.value = 'sql';
            nextTick(() => renderChart());
          },
          onApprovalRequired: (data) => {
            assistantMsg.approval = data;
            if (data.thread_id) threadId.value = data.thread_id;
            startApprovalPolling(assistantMsg);
          },
          onDelta: (chunk) => {
            assistantMsg.content += chunk;
            scrollBottom();
          },
          onDone: (data) => {
            if (data.thread_id) threadId.value = data.thread_id;
            assistantMsg.latencyMs = data.latency_ms;
            assistantMsg.streaming = false;
            if (data.awaiting_approval) {
              assistantMsg.statusLabel = '等待主管审批，结果将自动回显...';
              startApprovalPolling(assistantMsg);
            } else {
              assistantMsg.statusLabel = '';
            }
          },
          onError: (data) => {
            lastError.value = data.message;
            lastFailedQuery.value = q;
            queryInput.value = q;
            assistantMsg.content = assistantMsg.content || `请求失败：${data.message}`;
            assistantMsg.streaming = false;
          },
        },
        controller.signal
      );
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        assistantMsg.content += '\n\n（已由用户手动停止生成）';
      } else {
        const msgText = err instanceof Error ? err.message : '流式请求失败';
        lastError.value = msgText;
        lastFailedQuery.value = q;
        queryInput.value = q;
        assistantMsg.content = assistantMsg.content || `请求失败：${msgText}`;
        profile.value = getStoredGatewayProfile();
      }
    } finally {
      assistantMsg.streaming = false;
      if (activeAbort === controller) {
        streaming.value = false;
        activeAbort = null;
      }
      scrollBottom();
    }
  }

  function handleInlineResolve(msg: CopilotMessage, decision: 'approved' | 'rejected') {
    if (!msg.approval) return;
    const approvalId = msg.approval.approval_id;
    const label = decision === 'approved' ? '批准退款' : '驳回申请';
    dialog.warning({
      title: `确认${label}`,
      content: `确定对审批单 #${approvalId}（订单 ${msg.approval.order_no || '-'}）执行“${label}”？此操作将提交数据库事务并恢复 Agent 会话。`,
      positiveText: `确认${label}`,
      negativeText: '取消',
      onPositiveClick: async () => {
        resolvingId.value = approvalId;
        try {
          const res = await resolveApproval(approvalId, decision, `副驾驶内联${label}`);
          msg.approvalResolved = decision === 'approved' ? '已批准' : '已驳回';
          if (res.agent_resume?.final_answer) {
            msg.content += `\n\n${res.agent_resume.final_answer}`;
            msg.approvalFinalApplied = true;
          }
          startApprovalPolling(msg);
          message.success(`审批单 #${approvalId} 已${msg.approvalResolved}`);
        } catch (err: unknown) {
          message.error(err instanceof Error ? err.message : '审批提交失败');
        } finally {
          resolvingId.value = '';
        }
      },
    });
  }

  onMounted(async () => {
    profile.value = getStoredGatewayProfile();
    try {
      kbs.value = await listKbs();
    } catch {
      // ignore if backend not started yet
    }
  });

  onActivated(() => {
    profile.value = getStoredGatewayProfile();
  });

  onDeactivated(() => {
    abortStream();
  });

  onBeforeUnmount(() => {
    abortStream();
    stopApprovalPolling();
    disposeChart();
  });
</script>

<style scoped>
  .agent-copilot-page {
    display: flex;
    flex-direction: column;
  }

  .copilot-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.45fr) minmax(320px, 1fr);
    gap: 12px;
    min-height: 620px;
  }

  @media (max-width: 1080px) {
    .copilot-grid {
      grid-template-columns: 1fr;
    }
  }

  .chat-pane {
    height: calc(100vh - 210px);
    min-height: 540px;
  }

  .inspect-pane {
    height: calc(100vh - 210px);
    min-height: 540px;
    overflow-y: auto;
  }

  .message-scroll {
    flex: 1;
    overflow-y: auto;
    padding-right: 4px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .empty-guide {
    margin: auto;
    max-width: 560px;
    text-align: center;
    padding: 32px 16px;
  }

  .msg-row {
    display: flex;
  }

  .msg-row.is-user {
    justify-content: flex-end;
  }

  .msg-bubble {
    max-width: 88%;
    padding: 12px 14px;
    border-radius: 10px;
    border: 1px solid rgba(148, 163, 184, 0.28);
    background: rgba(148, 163, 184, 0.06);
  }

  .msg-row.is-user .msg-bubble {
    background: rgba(37, 99, 235, 0.1);
    border-color: rgba(37, 99, 235, 0.3);
  }

  .answer-text {
    white-space: pre-wrap;
    word-break: break-word;
    font-size: 13.5px;
    line-height: 1.65;
  }

  .step-strip {
    display: inline-flex;
    align-items: center;
    padding: 4px 10px;
    border-radius: 6px;
    background: rgba(37, 99, 235, 0.08);
  }

  .hitl-banner {
    padding: 10px 12px;
    border-radius: 8px;
    border: 1px solid rgba(245, 158, 11, 0.45);
    background: rgba(245, 158, 11, 0.08);
  }

  .policy-quote {
    padding: 6px 8px;
    border-left: 3px solid #2563eb;
    background: rgba(37, 99, 235, 0.06);
    border-radius: 0 4px 4px 0;
  }

  .composer-bar {
    margin-top: 12px;
    padding-top: 12px;
    border-top: 1px solid rgba(148, 163, 184, 0.24);
  }

  .sql-code {
    margin: 0;
    padding: 10px 12px;
    border-radius: 6px;
    font-size: 12px;
    white-space: pre-wrap;
    word-break: break-all;
    background: rgba(15, 23, 42, 0.06);
    border: 1px solid rgba(148, 163, 184, 0.25);
  }

  .chart-box {
    width: 100%;
    height: 220px;
  }

  .citation-item {
    padding: 10px;
    border-radius: 6px;
    border: 1px solid rgba(148, 163, 184, 0.25);
    background: rgba(148, 163, 184, 0.05);
  }

  .tabular-nums {
    font-variant-numeric: tabular-nums;
  }
</style>
