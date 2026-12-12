<template>
  <div class="space-y-4">
    <!-- 顶部活跃模型栈与运行状态 -->
    <n-card title="当前运行模型栈与存储引擎（Model-Agnostic Provider 状态）" size="small" :bordered="false">
      <template #header-extra>
        <n-button size="small" :loading="loading" @click="loadData">刷新监控与评测数据</n-button>
      </template>

      <div v-if="health" class="grid grid-cols-1 md:grid-cols-5 gap-3">
        <n-card size="small" embedded>
          <div class="text-xs text-gray-500">问答生成 LLM</div>
          <div class="font-semibold text-sm mt-1">{{ health.providers.llm.model }}</div>
          <n-tag size="tiny" type="primary" class="mt-1">{{ health.providers.llm.resolved }}</n-tag>
        </n-card>
        <n-card size="small" embedded>
          <div class="text-xs text-gray-500">向量嵌入 Embedding</div>
          <div class="font-semibold text-sm mt-1">
            {{ health.providers.embedding.model }} ({{ health.providers.embedding.dimensions }}d)
          </div>
          <n-tag size="tiny" type="info" class="mt-1">{{ health.providers.embedding.resolved }}</n-tag>
        </n-card>
        <n-card size="small" embedded>
          <div class="text-xs text-gray-500">精排重排序 Rerank</div>
          <div class="font-semibold text-sm mt-1">{{ health.providers.rerank.model }}</div>
          <n-tag size="tiny" type="success" class="mt-1">{{ health.providers.rerank.resolved }}</n-tag>
        </n-card>
        <n-card size="small" embedded>
          <div class="text-xs text-gray-500">文档视觉解析 OCR</div>
          <div class="font-semibold text-sm mt-1">{{ health.providers.ocr.model }}</div>
          <n-tag size="tiny" type="warning" class="mt-1">{{ health.providers.ocr.resolved }}</n-tag>
        </n-card>
        <n-card size="small" embedded>
          <div class="text-xs text-gray-500">混合检索与 BM25</div>
          <div class="font-semibold text-sm mt-1">ParadeDB (PG18)</div>
          <n-tag size="tiny" type="success" class="mt-1">{{ health.bm25_backend }}</n-tag>
        </n-card>
      </div>
    </n-card>

    <!-- 实时运行指标汇总 -->
    <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
      <n-card size="small" :bordered="false">
        <n-statistic label="累计问答审计记录" :value="logs.length" />
      </n-card>
      <n-card size="small" :bordered="false">
        <n-statistic label="平均端到端延迟" :value="`${avgLatencyMs} ms`" />
      </n-card>
      <n-card size="small" :bordered="false">
        <n-statistic label="启用 Rerank 占比" :value="`${rerankRatio}%`" />
      </n-card>
      <n-card size="small" :bordered="false">
        <n-statistic label="已跑通消融实验组数" :value="evalSummary?.results?.length ?? 0" />
      </n-card>
    </div>

    <!-- 消融实验定量结果可视化（来自 eval/results/ablation_summary.json） -->
    <n-card title="论文第 5 章 · E0–E5 消融实验定量对比（RAGAS + 经典 IR 指标）" size="small" :bordered="false">
      <template #header-extra>
        <n-tag v-if="evalSummary" size="small" type="success">
          样本 {{ evalSummary.sample_size }} 题 ｜ 裁判：{{ evalSummary.judge_model || '未启用' }}
        </n-tag>
        <n-tag v-else size="small" type="warning">尚未运行 eval/run_ablation.py</n-tag>
      </template>

      <div v-if="evalSummary" class="space-y-4">
        <div ref="ablationChartEl" style="height: 300px; width: 100%" />
        <n-data-table :columns="ablationResultColumns" :data="evalSummary.results" size="small" :bordered="false" />
      </div>
      <n-empty v-else description="运行 uv run python eval/run_ablation.py 后自动展示真实消融柱状图与指标表" />
    </n-card>

    <!-- 在线各阶段耗时拆解 + 审计日志 -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <n-card title="在线问答各阶段平均延迟拆解（实测日志）" size="small" :bordered="false">
        <div ref="latencyChartEl" style="height: 280px; width: 100%" />
      </n-card>

      <n-card title="最近问答审计与性能日志（qa_logs）" size="small" :bordered="false">
        <n-data-table
          :columns="logColumns"
          :data="logs"
          :loading="loading"
          :row-props="logRowProps"
          size="small"
          :bordered="false"
          :max-height="240"
        />
      </n-card>
    </div>

    <!-- 闭环反馈学习、高频提问统计与内容优化建议 -->
    <n-card title="知识库闭环学习与内容优化建议中心" size="small" :bordered="false">
      <template #header-extra>
        <div v-if="optimization" class="flex flex-wrap items-center gap-2">
          <n-tag size="small" type="info">总问答 {{ optimization.summary.total_queries }}</n-tag>
          <n-tag size="small" type="success">
            满意率 {{ optimization.summary.satisfaction_rate != null ? `${(optimization.summary.satisfaction_rate * 100).toFixed(1)}%` : '暂无评分' }}
          </n-tag>
          <n-tag size="small" type="warning">待处理缺口 {{ optimization.summary.open_gaps }}</n-tag>
          <n-tag size="small" type="primary">已学习 FAQ {{ optimization.summary.resolved_gaps }}</n-tag>
          <n-tag v-if="optimization.cache_stats" size="small" type="default">
            语义缓存 {{ optimization.cache_stats.entries }} 条 / 命中 {{ optimization.cache_stats.total_hits }} 次
          </n-tag>
          <n-button
            v-if="optimization.cache_stats && optimization.cache_stats.entries > 0"
            size="tiny"
            secondary
            type="warning"
            :loading="clearingCache"
            @click="handleClearCache"
          >
            清空缓存
          </n-button>
        </div>
      </template>

      <div v-if="optimization" class="space-y-4">
        <!-- 智能诊断建议 -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <n-alert
            v-for="(sug, idx) in optimization.suggestions"
            :key="idx"
            :type="sug.severity === 'high' ? 'error' : sug.severity === 'medium' ? 'warning' : 'info'"
            :title="`[${sug.category}] ${sug.title}`"
          >
            {{ sug.detail }}
          </n-alert>
        </div>

        <!-- 高频提问 + 待补全知识缺口 -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <n-card title="高频提问统计（Top-N）" size="small" embedded>
            <n-data-table
              :columns="hotQuestionColumns"
              :data="optimization.hot_questions"
              :loading="loading"
              size="small"
              :bordered="false"
              :max-height="260"
            />
          </n-card>

          <n-card title="待优化知识缺口（拒答 / 差评 / 低置信度）" size="small" embedded>
            <n-data-table
              :columns="gapColumns"
              :data="optimization.knowledge_gaps"
              :loading="loading"
              size="small"
              :bordered="false"
              :max-height="260"
            />
          </n-card>
        </div>
      </div>
    </n-card>

    <!-- 一键补充 FAQ 学习弹窗 -->
    <n-modal v-model:show="showLearnModal" preset="card" title="补充标准 FAQ 并回流知识库" style="width: 660px">
      <div class="space-y-3">
        <div>
          <div class="text-xs text-gray-500 mb-1">目标知识库</div>
          <n-select v-model:value="learnForm.kbId" :options="kbOptions" />
        </div>
        <div>
          <div class="text-xs text-gray-500 mb-1">高频问题</div>
          <n-input v-model:value="learnForm.question" />
        </div>
        <div v-if="learnForm.feedbackNote || learnForm.sampleAnswer" class="text-xs bg-slate-50 p-2.5 rounded border space-y-1">
          <div v-if="learnForm.feedbackNote"><b>用户/管理员反馈备注：</b>{{ learnForm.feedbackNote }}</div>
          <div v-if="learnForm.sampleAnswer" class="text-gray-600"><b>原历史回答摘要：</b>{{ learnForm.sampleAnswer }}</div>
        </div>
        <div>
          <div class="flex items-center justify-between mb-1">
            <span class="text-xs text-gray-500">标准纠偏回答（提交后将自动生成 1024 维向量与 BM25 索引）</span>
            <n-button size="tiny" type="info" secondary :loading="draftingFaq" @click="handleDraftFaq">
              AI 辅助起草
            </n-button>
          </div>
          <n-input
            v-model:value="learnForm.answer"
            type="textarea"
            :autosize="{ minRows: 4, maxRows: 8 }"
            placeholder="请输入核实后的标准答复，或点击右上角“AI 辅助起草”生成后微调..."
          />
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <n-button @click="showLearnModal = false">取消</n-button>
          <n-button type="primary" :loading="learningFaq" @click="handleConfirmLearn">确认入库学习</n-button>
        </div>
      </div>
    </n-modal>

    <!-- 审计日志详情抽屉 -->
    <n-drawer v-model:show="showLogDrawer" width="560">
      <n-drawer-content :title="activeLog ? `审计日志 #${activeLog.id}` : '日志详情'">
        <div v-if="activeLog" class="space-y-3 text-xs">
          <n-descriptions bordered :column="2" size="small">
            <n-descriptions-item label="用户">{{ activeLog.user_id }}</n-descriptions-item>
            <n-descriptions-item label="检索模式">{{ activeLog.retrieval_mode }}</n-descriptions-item>
            <n-descriptions-item label="Top Score">{{ activeLog.top_score != null ? activeLog.top_score.toFixed(4) : '-' }}</n-descriptions-item>
            <n-descriptions-item label="总耗时">{{ activeLog.latency_ms }} ms</n-descriptions-item>
          </n-descriptions>
          <div>
            <div class="font-semibold text-gray-600 mb-1">用户提问</div>
            <div class="p-2.5 rounded bg-slate-50 border whitespace-pre-wrap">{{ activeLog.question }}</div>
          </div>
          <div>
            <div class="font-semibold text-gray-600 mb-1">系统回答</div>
            <div class="p-2.5 rounded bg-slate-50 border whitespace-pre-wrap max-h-60 overflow-y-auto">{{ activeLog.answer }}</div>
          </div>
          <div v-if="activeLog.feedback_note">
            <div class="font-semibold text-amber-700 mb-1">反馈备注</div>
            <div class="p-2 rounded bg-amber-50 border">{{ activeLog.feedback_note }}</div>
          </div>
          <div v-if="activeLog.citations_json?.length">
            <div class="font-semibold text-gray-600 mb-1">引用依据 ({{ activeLog.citations_json.length }})</div>
            <div class="space-y-1.5">
              <div v-for="c in activeLog.citations_json" :key="c.ref_index" class="p-2 rounded border bg-white">
                <div class="font-semibold">[{{ c.ref_index }}] {{ c.filename }} · P{{ c.page_no }}</div>
                <div class="text-gray-500 mt-1">{{ c.snippet }}</div>
              </div>
            </div>
          </div>
        </div>
      </n-drawer-content>
    </n-drawer>
  </div>
</template>

<script setup lang="ts">
  import { computed, h, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue';
  import { NButton, NSpace, NTag, useMessage, type DataTableColumns } from 'naive-ui';
  import * as echarts from 'echarts';
  import {
    clearSemanticCache,
    draftFaqAnswer,
    getEvalSummary,
    getHealth,
    getOptimizationOverview,
    ignoreKnowledgeGap,
    learnFaqEntry,
    listKbs,
    listQaLogs,
    type AblationRow,
    type EvalSummaryResponse,
    type HealthResponse,
    type HotQuestionItem,
    type KnowledgeBaseItem,
    type KnowledgeGapItem,
    type OptimizationOverviewResponse,
    type QALogItem,
  } from '@/api/rag';

  const message = useMessage();
  const loading = ref(false);
  const health = ref<HealthResponse | null>(null);
  const logs = ref<QALogItem[]>([]);
  const kbs = ref<KnowledgeBaseItem[]>([]);
  const evalSummary = ref<EvalSummaryResponse['summary']>(null);
  const optimization = ref<OptimizationOverviewResponse | null>(null);

  const showLearnModal = ref(false);
  const draftingFaq = ref(false);
  const learningFaq = ref(false);
  const clearingCache = ref(false);
  const showLogDrawer = ref(false);
  const activeLog = ref<QALogItem | null>(null);
  const learnForm = reactive({
    kbId: 1,
    question: '',
    answer: '',
    feedbackNote: '',
    sampleAnswer: '',
    logIds: [] as number[],
  });

  const logRowProps = (row: QALogItem) => ({
    style: 'cursor: pointer;',
    onClick: () => {
      activeLog.value = row;
      showLogDrawer.value = true;
    },
  });

  const kbOptions = computed(() => kbs.value.map((kb) => ({ label: `${kb.name} (#${kb.id})`, value: kb.id })));

  const latencyChartEl = ref<HTMLElement | null>(null);
  const ablationChartEl = ref<HTMLElement | null>(null);
  let latencyChart: echarts.ECharts | null = null;
  let ablationChart: echarts.ECharts | null = null;

  const avgLatencyMs = computed(() => {
    if (!logs.value.length) return 0;
    const sum = logs.value.reduce((acc, item) => acc + (item.latency_ms || 0), 0);
    return Math.round(sum / logs.value.length);
  });

  const rerankRatio = computed(() => {
    if (!logs.value.length) return 0;
    const cnt = logs.value.filter((item) => item.use_rerank).length;
    return Math.round((cnt / logs.value.length) * 100);
  });

  const pct = (v: number | null | undefined) => (v == null ? '-' : `${(v * 100).toFixed(1)}%`);

  const ablationResultColumns: DataTableColumns<AblationRow> = [
    { title: '实验组', key: 'label', minWidth: 200 },
    { title: 'Recall@5', key: 'recall_at_5', width: 90, render: (r) => pct(r.recall_at_5) },
    { title: '扫描件Recall', key: 'scanned_recall_at_5', width: 105, render: (r) => pct(r.scanned_recall_at_5) },
    { title: 'MRR@5', key: 'mrr_at_5', width: 80, render: (r) => r.mrr_at_5.toFixed(3) },
    { title: 'Ctx Precision', key: 'context_precision', width: 105, render: (r) => pct(r.context_precision) },
    { title: 'Ctx Recall', key: 'context_recall', width: 95, render: (r) => pct(r.context_recall) },
    { title: 'Faithfulness', key: 'faithfulness', width: 100, render: (r) => pct(r.faithfulness) },
    { title: 'Relevancy', key: 'response_relevancy', width: 95, render: (r) => pct(r.response_relevancy) },
    { title: '拒答 F1', key: 'refusal_f1', width: 85, render: (r) => pct(r.refusal_f1) },
    { title: 'P50(ms)', key: 'p50_latency_ms', width: 85 },
  ];

  const logColumns: DataTableColumns<QALogItem> = [
    { title: 'ID', key: 'id', width: 55 },
    { title: '用户问题', key: 'question', ellipsis: { tooltip: true } },
    {
      title: '模式',
      key: 'retrieval_mode',
      width: 78,
      render: (r) => h(NTag, { size: 'tiny', type: 'info' }, () => r.retrieval_mode),
    },
    {
      title: '评价',
      key: 'feedback',
      width: 64,
      render: (r) => {
        if (r.feedback === 1) return h(NTag, { size: 'tiny', type: 'success' }, () => '👍');
        if (r.feedback === -1) return h(NTag, { size: 'tiny', type: 'warning' }, () => '👎');
        return r.is_refused ? h(NTag, { size: 'tiny', type: 'error' }, () => '拒答') : '-';
      },
    },
    {
      title: '耗时',
      key: 'latency_ms',
      width: 75,
      render: (r) => `${r.latency_ms}ms`,
    },
  ];

  const hotQuestionColumns: DataTableColumns<HotQuestionItem> = [
    { title: '高频问题', key: 'question', ellipsis: { tooltip: true } },
    { title: '频次', key: 'ask_count', width: 56 },
    {
      title: '均分',
      key: 'avg_top_score',
      width: 68,
      render: (r) => (r.avg_top_score != null ? r.avg_top_score.toFixed(3) : '-'),
    },
    {
      title: '👍 / 👎',
      key: 'feedback',
      width: 72,
      render: (r) => `${r.up_count} / ${r.down_count}`,
    },
  ];

  const gapColumns: DataTableColumns<KnowledgeGapItem> = [
    { title: '待补全问题', key: 'question', ellipsis: { tooltip: true } },
    { title: '触发原因', key: 'gap_reason', width: 135, ellipsis: { tooltip: true } },
    {
      title: '操作',
      key: 'actions',
      width: 145,
      render: (row) =>
        h(NSpace, { size: 'small' }, () => [
          h(
            NButton,
            { size: 'tiny', type: 'primary', secondary: true, onClick: () => openLearnModal(row) },
            () => '补充学习'
          ),
          h(
            NButton,
            { size: 'tiny', secondary: true, onClick: () => handleIgnoreGap(row) },
            () => '忽略'
          ),
        ]),
    },
  ];

  function openLearnModal(gap: KnowledgeGapItem) {
    learnForm.kbId = gap.kb_ids?.[0] || kbs.value[0]?.id || 1;
    learnForm.question = gap.question;
    learnForm.answer = '';
    learnForm.feedbackNote = gap.feedback_note || '';
    learnForm.sampleAnswer = gap.sample_answer || '';
    learnForm.logIds = gap.log_ids || [];
    showLearnModal.value = true;
  }

  async function handleClearCache() {
    clearingCache.value = true;
    try {
      const res = await clearSemanticCache();
      message.success(`已清理 ${res.cleared} 条语义缓存`);
      await loadData();
    } catch (err: any) {
      message.error(`清理缓存失败：${err?.message || err}`);
    } finally {
      clearingCache.value = false;
    }
  }

  async function handleDraftFaq() {
    if (!learnForm.question.trim()) return;
    draftingFaq.value = true;
    try {
      const res = await draftFaqAnswer({
        question: learnForm.question.trim(),
        kb_ids: [learnForm.kbId],
        feedback_note: learnForm.feedbackNote,
      });
      learnForm.answer = res.draft_answer;
    } catch (err: any) {
      message.error(`起草失败：${err?.message || err}`);
    } finally {
      draftingFaq.value = false;
    }
  }

  async function handleConfirmLearn() {
    if (!learnForm.question.trim() || !learnForm.answer.trim()) {
      message.warning('请填写问题与标准答复');
      return;
    }
    learningFaq.value = true;
    try {
      await learnFaqEntry({
        kb_id: learnForm.kbId,
        question: learnForm.question.trim(),
        standard_answer: learnForm.answer.trim(),
        log_ids: learnForm.logIds,
      });
      message.success('已写入 FAQ 纠偏库并建立向量与 BM25 索引！');
      showLearnModal.value = false;
      await loadData();
    } catch (err: any) {
      message.error(`入库学习失败：${err?.message || err}`);
    } finally {
      learningFaq.value = false;
    }
  }

  async function handleIgnoreGap(gap: KnowledgeGapItem) {
    try {
      await ignoreKnowledgeGap(gap.log_ids);
      message.info('已忽略该条缺口记录');
      await loadData();
    } catch (err: any) {
      message.error(`操作失败：${err?.message || err}`);
    }
  }

  function renderLatencyChart() {
    if (!latencyChartEl.value) return;
    if (!latencyChart) {
      latencyChart = echarts.init(latencyChartEl.value);
    }
    const avgOf = (key: string) => {
      const vals = logs.value
        .map((l) => l.metrics_json?.[key])
        .filter((v): v is number => typeof v === 'number');
      if (!vals.length) return 0;
      return Math.round(vals.reduce((a, b) => a + b, 0) / vals.length);
    };

    latencyChart.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'axis' },
      grid: { left: 48, right: 20, top: 24, bottom: 32 },
      xAxis: { type: 'category', data: ['Embedding', 'Dense向量', 'BM25稀疏', 'Rerank精排', 'LLM生成'] },
      yAxis: { type: 'value', name: 'ms' },
      series: [
        {
          name: '平均耗时(ms)',
          type: 'bar',
          barWidth: '45%',
          itemStyle: { borderRadius: [6, 6, 0, 0], color: '#2080f0' },
          data: [
            avgOf('embedding_ms'),
            avgOf('dense_ms'),
            avgOf('bm25_ms'),
            avgOf('rerank_ms'),
            avgOf('generation_ms'),
          ],
        },
      ],
    });
  }

  function renderAblationChart() {
    if (!ablationChartEl.value || !evalSummary.value?.results?.length) return;
    if (!ablationChart) {
      ablationChart = echarts.init(ablationChartEl.value);
    }
    const rows = evalSummary.value.results;
    const groups = rows.map((r) => r.group);
    const toPct = (v: number | null) => (v == null ? 0 : Number((v * 100).toFixed(1)));

    ablationChart.setOption({
      backgroundColor: 'transparent',
      tooltip: { trigger: 'axis', valueFormatter: (v: any) => `${v}%` },
      legend: { top: 0 },
      grid: { left: 48, right: 20, top: 38, bottom: 30 },
      xAxis: { type: 'category', data: groups },
      yAxis: { type: 'value', max: 100, name: '%' },
      series: [
        { name: 'Recall@5', type: 'bar', data: rows.map((r) => toPct(r.recall_at_5)) },
        { name: '扫描件 Recall@5', type: 'bar', data: rows.map((r) => toPct(r.scanned_recall_at_5)) },
        { name: 'Context Recall', type: 'bar', data: rows.map((r) => toPct(r.context_recall)) },
        { name: 'Faithfulness', type: 'bar', data: rows.map((r) => toPct(r.faithfulness)) },
        { name: 'Response Relevancy', type: 'bar', data: rows.map((r) => toPct(r.response_relevancy)) },
      ],
    });
  }

  async function loadData() {
    loading.value = true;
    try {
      const [hRes, lRes, eRes, oRes, kbRes] = await Promise.all([
        getHealth(),
        listQaLogs(50),
        getEvalSummary(),
        getOptimizationOverview(500),
        listKbs(),
      ]);
      health.value = hRes;
      logs.value = lRes;
      evalSummary.value = eRes.available ? eRes.summary : null;
      optimization.value = oRes;
      kbs.value = kbRes;
      await nextTick();
      renderLatencyChart();
      renderAblationChart();
    } catch (err: any) {
      message.warning(`监控数据加载失败：${err?.message || err}`);
    } finally {
      loading.value = false;
    }
  }

  function handleResize() {
    latencyChart?.resize();
    ablationChart?.resize();
  }

  onMounted(() => {
    loadData();
    window.addEventListener('resize', handleResize);
  });

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleResize);
    latencyChart?.dispose();
    ablationChart?.dispose();
  });
</script>
