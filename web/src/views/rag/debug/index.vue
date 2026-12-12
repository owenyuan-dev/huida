<template>
  <div class="space-y-4">
    <!-- 检索参数控制面板 -->
    <n-card title="检索策略对比调试台（粗排召回 → RRF 融合 → 精排重排序）" size="small" :bordered="false">
      <div class="space-y-3">
        <div class="flex flex-wrap gap-2">
          <n-input
            v-model:value="query"
            placeholder="输入测试问题，例如：智检通出现 ERR-402 故障怎么处理？"
            style="flex: 1; min-width: 280px"
            @keydown.enter="handleEnterKey"
          />
          <n-button type="primary" :loading="loading" @click="runRetrieve">执行检索对比</n-button>
        </div>

        <div class="flex flex-wrap items-center gap-2 text-xs">
          <span class="text-gray-400">快捷测试：</span>
          <n-tag
            v-for="sample in sampleQueries"
            :key="sample"
            size="small"
            class="cursor-pointer"
            @click="useSampleQuery(sample)"
          >
            {{ sample }}
          </n-tag>
        </div>

        <div class="flex flex-wrap items-center gap-4 text-sm">
          <div class="flex items-center gap-2">
            <span class="text-gray-500">知识库：</span>
            <n-select
              v-model:value="selectedKbIds"
              multiple
              clearable
              size="small"
              style="min-width: 200px"
              placeholder="全部知识库"
              :options="kbOptions"
            />
          </div>

          <div class="flex items-center gap-2">
            <span class="text-gray-500">召回模式：</span>
            <n-radio-group v-model:value="retrievalMode" size="small">
              <n-radio-button value="hybrid">Hybrid (Dense + BM25 + RRF)</n-radio-button>
              <n-radio-button value="dense">仅稠密向量 (Dense)</n-radio-button>
              <n-radio-button value="bm25">仅关键词 (BM25)</n-radio-button>
            </n-radio-group>
          </div>

          <n-checkbox v-model:checked="useRerank">启用 Cross-Encoder 精排</n-checkbox>
          <n-checkbox v-model:checked="useQueryRewrite">启用查询改写与拆解</n-checkbox>

          <div class="flex items-center gap-1">
            <span class="text-gray-500 text-xs">Top-K：</span>
            <n-input-number v-model:value="topK" size="tiny" :min="1" :max="50" style="width: 72px" />
          </div>
          <div class="flex items-center gap-1">
            <span class="text-gray-500 text-xs">Top-N：</span>
            <n-input-number v-model:value="topN" size="tiny" :min="1" :max="20" style="width: 72px" />
          </div>
          <div class="flex items-center gap-1">
            <span class="text-gray-500 text-xs">单文档上限：</span>
            <n-input-number v-model:value="maxPerDoc" size="tiny" :min="1" :max="10" style="width: 72px" />
          </div>
          <div class="flex items-center gap-1">
            <span class="text-gray-500 text-xs">拒答阈值 τ：</span>
            <n-input-number
              v-model:value="refusalThreshold"
              size="tiny"
              :min="0"
              :max="1"
              :step="0.05"
              style="width: 82px"
            />
          </div>
        </div>
      </div>
    </n-card>

    <!-- 汇总状态与耗时拆解 -->
    <div v-if="result" class="grid grid-cols-2 md:grid-cols-7 gap-3">
      <n-card size="small" :bordered="false">
        <n-statistic label="BM25 检索引擎" :value="result.bm25_backend" />
      </n-card>
      <n-card size="small" :bordered="false">
        <n-statistic label="Query改写耗时" :value="`${result.timings_ms.query_rewrite_ms ?? 0} ms`" />
      </n-card>
      <n-card size="small" :bordered="false">
        <n-statistic label="Embedding 耗时" :value="`${result.timings_ms.embedding_ms ?? 0} ms`" />
      </n-card>
      <n-card size="small" :bordered="false">
        <n-statistic label="Dense 向量耗时" :value="`${result.timings_ms.dense_ms ?? 0} ms`" />
      </n-card>
      <n-card size="small" :bordered="false">
        <n-statistic label="BM25 稀疏耗时" :value="`${result.timings_ms.bm25_ms ?? 0} ms`" />
      </n-card>
      <n-card size="small" :bordered="false">
        <n-statistic label="Rerank 精排耗时" :value="`${result.timings_ms.rerank_ms ?? 0} ms`" />
      </n-card>
      <n-card size="small" :bordered="false">
        <div class="text-xs text-gray-500 mb-1">最高分 / 拒答判定</div>
        <div class="flex items-center gap-2 mt-1">
          <span class="text-lg font-bold">{{ result.top_score != null ? result.top_score.toFixed(4) : '-' }}</span>
          <n-tag :type="result.is_refused ? 'warning' : 'success'" size="small">
            {{ result.is_refused ? '触发拒答' : '通过' }}
          </n-tag>
        </div>
      </n-card>
    </div>

    <n-alert v-if="result?.is_refused" type="warning" :title="result.refusal_reason" />
    <n-alert
      v-if="result?.rewritten_queries && result.rewritten_queries.length > 1"
      type="info"
      :title="`已触发查询拆解（${result.rewritten_queries.length} 条子查询联合 RRF 召回）`"
    >
      {{ result.rewritten_queries.join('  |  ') }}
    </n-alert>

    <!-- 四阶段候选排序明细 -->
    <n-card v-if="result" size="small" :bordered="false">
      <n-tabs type="line" animated>
        <n-tab-pane name="final" :tab="`① 最终送入生成 Top-N (${result.final_candidates.length})`">
          <div class="space-y-3">
            <n-card v-for="(item, idx) in result.final_candidates" :key="item.chunk_id" size="small" embedded>
              <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div class="flex flex-wrap items-center gap-2">
                  <n-tag type="primary" size="small">Final #{{ idx + 1 }}</n-tag>
                  <span class="font-semibold text-sm">{{ item.filename }}</span>
                  <n-tag size="tiny" type="info">P{{ item.page_no }}</n-tag>
                  <span class="text-xs text-gray-500">{{ item.heading_path || '正文' }}</span>
                </div>
                <div class="flex flex-wrap gap-1.5">
                  <n-tag v-if="item.dense_rank" size="tiny">Dense #{{ item.dense_rank }} ({{ item.dense_score?.toFixed(4) }})</n-tag>
                  <n-tag v-if="item.bm25_rank" size="tiny" type="warning">BM25 #{{ item.bm25_rank }} ({{ item.bm25_score?.toFixed(4) }})</n-tag>
                  <n-tag v-if="item.rrf_score" size="tiny" type="info">RRF {{ item.rrf_score.toFixed(5) }}</n-tag>
                  <n-tag v-if="item.rerank_score != null" size="tiny" type="success">Rerank {{ item.rerank_score.toFixed(4) }}</n-tag>
                </div>
              </div>
              <div class="text-xs whitespace-pre-wrap leading-relaxed text-gray-700">{{ item.content }}</div>
            </n-card>
          </div>
        </n-tab-pane>

        <n-tab-pane name="fused" :tab="`② RRF 融合粗排 (${result.fused_candidates.length})`">
          <n-data-table :columns="fusedColumns" :data="result.fused_candidates" :row-props="rowProps" size="small" />
        </n-tab-pane>

        <n-tab-pane name="dense" :tab="`③ Dense 向量路 (${result.dense_candidates.length})`">
          <n-data-table :columns="denseColumns" :data="result.dense_candidates" :row-props="rowProps" size="small" />
        </n-tab-pane>

        <n-tab-pane name="bm25" :tab="`④ ParadeDB 中文 BM25 路 (${result.bm25_candidates.length})`">
          <n-data-table :columns="bm25Columns" :data="result.bm25_candidates" :row-props="rowProps" size="small" />
        </n-tab-pane>
      </n-tabs>
    </n-card>

    <!-- 候选切片完整文本预览弹窗 -->
    <n-modal v-model:show="showChunkModal" preset="card" title="候选切片全文与打分明细" style="width: 680px">
      <ChunkDetailView
        v-if="previewChunk"
        :filename="previewChunk.filename"
        :page-no="previewChunk.page_no"
        :heading-path="previewChunk.heading_path"
        :snippet="previewChunk.content"
        :parent-content="previewChunk.parent_content"
        :contextual-prefix="previewChunk.contextual_prefix"
        :dense-rank="previewChunk.dense_rank"
        :dense-score="previewChunk.dense_score"
        :bm25-rank="previewChunk.bm25_rank"
        :bm25-score="previewChunk.bm25_score"
        :rrf-score="previewChunk.rrf_score"
        :rerank-score="previewChunk.rerank_score"
      />
    </n-modal>
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted, ref } from 'vue';
  import { useMessage, type DataTableColumns } from 'naive-ui';
  import ChunkDetailView from '../components/ChunkDetailView.vue';
  import {
    debugRetrieve,
    listKbs,
    type CandidateChunkItem,
    type DebugRetrieveResponse,
    type KnowledgeBaseItem,
    type RetrievalMode,
  } from '@/api/rag';

  const message = useMessage();

  const kbs = ref<KnowledgeBaseItem[]>([]);
  const selectedKbIds = ref<number[]>([]);
  const query = ref('');
  const retrievalMode = ref<RetrievalMode>('hybrid');
  const useRerank = ref(true);
  const useQueryRewrite = ref(true);
  const topK = ref(20);
  const topN = ref(5);
  const maxPerDoc = ref(3);
  const refusalThreshold = ref(0.58);
  const loading = ref(false);
  const result = ref<DebugRetrieveResponse | null>(null);
  const showChunkModal = ref(false);
  const previewChunk = ref<CandidateChunkItem | null>(null);

  const sampleQueries = [
    '智检通系统对服务器内存和数据库有什么要求？',
    '请对比运营角色和客服角色的权限区别',
    '量子计算机在火星农业中的应用（测试拒答）',
  ];

  const rowProps = (row: CandidateChunkItem) => ({
    style: 'cursor: pointer;',
    onClick: () => {
      previewChunk.value = row;
      showChunkModal.value = true;
    },
  });

  function handleEnterKey(e: KeyboardEvent) {
    if (e.isComposing || e.keyCode === 229) return;
    runRetrieve();
  }

  function useSampleQuery(q: string) {
    query.value = q;
    runRetrieve();
  }

  const kbOptions = computed(() =>
    kbs.value.map((kb) => ({ label: `${kb.name} (${kb.chunk_count}切片)`, value: kb.id }))
  );

  const fusedColumns: DataTableColumns<CandidateChunkItem> = [
    { title: 'Chunk ID', key: 'chunk_id', width: 90 },
    { title: '文档', key: 'filename', width: 160, ellipsis: { tooltip: true } },
    { title: '页码', key: 'page_no', width: 64 },
    {
      title: 'Dense 排名/分',
      key: 'dense_rank',
      width: 130,
      render: (r) => (r.dense_rank ? `#${r.dense_rank} (${r.dense_score?.toFixed(4)})` : '-'),
    },
    {
      title: 'BM25 排名/分',
      key: 'bm25_rank',
      width: 130,
      render: (r) => (r.bm25_rank ? `#${r.bm25_rank} (${r.bm25_score?.toFixed(4)})` : '-'),
    },
    {
      title: 'RRF 分值',
      key: 'rrf_score',
      width: 110,
      render: (r) => (r.rrf_score != null ? r.rrf_score.toFixed(5) : '-'),
    },
    { title: '内容预览', key: 'content', ellipsis: { tooltip: true } },
  ];

  const denseColumns: DataTableColumns<CandidateChunkItem> = [
    { title: '排名', key: 'dense_rank', width: 64 },
    { title: '余弦相似度', key: 'dense_score', width: 110, render: (r) => r.dense_score?.toFixed(4) ?? '-' },
    { title: '文档', key: 'filename', width: 160, ellipsis: { tooltip: true } },
    { title: '页码', key: 'page_no', width: 64 },
    { title: '内容预览', key: 'content', ellipsis: { tooltip: true } },
  ];

  const bm25Columns: DataTableColumns<CandidateChunkItem> = [
    { title: '排名', key: 'bm25_rank', width: 64 },
    { title: 'BM25 得分', key: 'bm25_score', width: 110, render: (r) => r.bm25_score?.toFixed(4) ?? '-' },
    { title: '文档', key: 'filename', width: 160, ellipsis: { tooltip: true } },
    { title: '页码', key: 'page_no', width: 64 },
    { title: '内容预览', key: 'content', ellipsis: { tooltip: true } },
  ];

  async function runRetrieve() {
    if (!query.value.trim()) {
      message.warning('请输入测试查询语句');
      return;
    }
    loading.value = true;
    try {
      result.value = await debugRetrieve({
        query: query.value.trim(),
        kb_ids: selectedKbIds.value.length ? selectedKbIds.value : null,
        retrieval_mode: retrievalMode.value,
        use_rerank: useRerank.value,
        use_query_rewrite: useQueryRewrite.value,
        top_k: topK.value,
        top_n: topN.value,
        max_per_doc: maxPerDoc.value,
        refusal_threshold: refusalThreshold.value,
      });
    } catch (err: any) {
      message.error(`检索调试失败：${err?.message || err}`);
    } finally {
      loading.value = false;
    }
  }

  onMounted(async () => {
    try {
      kbs.value = await listKbs();
    } catch (err: any) {
      message.warning(`加载知识库列表失败：${err?.message || err}`);
    }
  });
</script>
