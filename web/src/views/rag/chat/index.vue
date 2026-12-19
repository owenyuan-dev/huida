<template>
  <div class="rag-chat-page">
    <!-- 顶部策略配置栏 -->
    <n-card size="small" :bordered="false" class="mb-3">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex flex-wrap items-center gap-3">
          <span class="font-medium text-sm">知识库：</span>
          <n-select
            v-model:value="selectedKbIds"
            multiple
            clearable
            size="small"
            style="min-width: 220px"
            placeholder="默认检索全部知识库"
            :options="kbOptions"
          />
          <span class="font-medium text-sm">检索策略：</span>
          <n-radio-group v-model:value="retrievalMode" size="small">
            <n-radio-button value="hybrid">混合 (RRF)</n-radio-button>
            <n-radio-button value="dense">纯向量</n-radio-button>
            <n-radio-button value="bm25">纯 BM25</n-radio-button>
          </n-radio-group>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-checkbox v-model:checked="useRerank">启用 Rerank 精排</n-checkbox>
            </template>
            Cross-Encoder 交叉编码器精排，显著提升 Top-5 准确度并支持置信度拒答
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-checkbox v-model:checked="useParentContext">父块上下文回溯</n-checkbox>
            </template>
            用精确子块检索，送入完整父段落上下文给大模型以保留完整章节语义
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-checkbox v-model:checked="useQueryRewrite">启用查询改写</n-checkbox>
            </template>
            对复合/对比类多跳提问自动拆解为多个子查询联合召回（简单问句 0ms 直通）
          </n-tooltip>
          <n-tooltip trigger="hover">
            <template #trigger>
              <n-checkbox v-model:checked="useSemanticCache">语义缓存</n-checkbox>
            </template>
            高频相似提问直接命中 pgvector 语义缓存，毫秒级响应并节省模型费用
          </n-tooltip>
        </div>

        <div class="flex items-center gap-2">
          <n-tag v-if="healthInfo" type="success" size="small" round>
            {{ healthInfo.providers.llm.model }} · {{ healthInfo.bm25_backend }}
          </n-tag>
          <n-button size="small" secondary @click="clearMessages">清空对话</n-button>
        </div>
      </div>
    </n-card>

    <!-- 主工作区：左侧流式对话 + 右侧引用溯源抽屉 -->
    <div class="chat-workspace">
      <n-card :bordered="false" class="chat-main" content-style="display:flex;flex-direction:column;height:100%;padding:16px;">
        <div ref="scrollContainer" class="message-list">
          <div v-if="messages.length === 0" class="empty-state">
            <h3 class="text-lg font-semibold mb-2">企业知识库智能问答（带引用页码溯源）</h3>
            <p class="text-gray-500 text-sm mb-4">
              支持稠密向量 + ParadeDB 中文 BM25 + RRF 融合 + 交叉编码器精排与安全拒答
            </p>
            <div class="flex flex-wrap justify-center gap-2">
              <n-button
                v-for="sample in sampleQuestions"
                :key="sample"
                size="small"
                secondary
                type="primary"
                @click="askSample(sample)"
              >
                {{ sample }}
              </n-button>
            </div>
          </div>

          <div
            v-for="msg in messages"
            :key="msg.id"
            class="message-item"
            :class="msg.role === 'user' ? 'is-user' : 'is-assistant'"
          >
            <div class="message-bubble">
              <div class="flex items-center justify-between gap-2 mb-1">
                <span class="text-xs font-semibold opacity-75">
                  {{ msg.role === 'user' ? '提问' : `知识库助手${msg.model ? ' · ' + msg.model : ''}` }}
                </span>
                <n-tag v-if="msg.isRefused" type="warning" size="tiny">已触发防幻觉拒答</n-tag>
                <n-tag v-if="msg.cacheHit" type="success" size="tiny">
                  ⚡ 语义缓存命中{{ msg.cacheSimilarity != null ? ` (${(msg.cacheSimilarity * 100).toFixed(1)}%)` : '' }}
                </n-tag>
                <n-tag v-if="msg.rewrittenQueries && msg.rewrittenQueries.length > 1" type="info" size="tiny">
                  查询拆解 ×{{ msg.rewrittenQueries.length }}
                </n-tag>
              </div>

              <!-- 检索/生成阶段实时提示 -->
              <div v-if="msg.statusText && msg.streaming" class="stage-banner mb-2">
                <n-spin size="small" />
                <span class="text-xs ml-2">{{ msg.statusText }}</span>
              </div>

              <!-- Markdown 正文（仅将有效引用编号转为可点击溯源角标） -->
              <div
                class="markdown-body"
                v-html="renderAnswerHtml(msg)"
                @click="handleCitationClick($event, msg)"
              />

              <!-- 底部引用标签与耗时条 -->
              <div v-if="msg.role === 'assistant' && !msg.streaming" class="mt-3 pt-2 border-t border-gray-100">
                <div v-if="msg.citations.length > 0" class="flex flex-wrap items-center gap-1.5 mb-2">
                  <span class="text-xs text-gray-500">引用来源：</span>
                  <n-tag
                    v-for="cit in msg.citations"
                    :key="cit.ref_index"
                    size="small"
                    :type="activeMsgId === msg.id && activeCitation?.chunk_id === cit.chunk_id ? 'primary' : 'info'"
                    class="cursor-pointer"
                    @click="selectCitation(msg, cit)"
                  >
                    [{{ cit.ref_index }}] {{ cit.filename }} · P{{ cit.page_no }}
                  </n-tag>
                </div>

                <div class="flex flex-wrap items-center justify-between gap-2 mt-1">
                  <div v-if="msg.timingsMs && Object.keys(msg.timingsMs).length" class="flex flex-wrap gap-2 text-xs text-gray-400">
                    <span v-if="msg.timingsMs.ttft_ms">首字 TTFT: {{ msg.timingsMs.ttft_ms }}ms</span>
                    <span v-if="msg.timingsMs.query_rewrite_ms">改写: {{ msg.timingsMs.query_rewrite_ms }}ms</span>
                    <span v-if="msg.timingsMs.dense_ms !== undefined">向量: {{ msg.timingsMs.dense_ms }}ms</span>
                    <span v-if="msg.timingsMs.bm25_ms !== undefined">BM25: {{ msg.timingsMs.bm25_ms }}ms</span>
                    <span v-if="msg.timingsMs.rerank_ms !== undefined">重排: {{ msg.timingsMs.rerank_ms }}ms</span>
                    <span v-if="msg.timingsMs.total_ms">总耗时: {{ msg.timingsMs.total_ms }}ms</span>
                  </div>
                  <div class="flex items-center gap-1.5 text-xs">
                    <n-button v-if="msg.content" size="tiny" secondary @click="copyAnswer(msg.content)">
                      复制
                    </n-button>
                    <n-button
                      v-if="msg.sourceQuestion"
                      size="tiny"
                      secondary
                      :disabled="isStreaming"
                      @click="retryMessage(msg)"
                    >
                      重试
                    </n-button>
                    <template v-if="msg.logId && canSubmitFeedback">
                      <n-button
                        size="tiny"
                        :type="msg.feedback === 1 ? 'success' : 'default'"
                        :secondary="msg.feedback !== 1"
                        @click="sendFeedback(msg, 1)"
                      >
                        👍 有帮助
                      </n-button>
                      <n-button
                        size="tiny"
                        :type="msg.feedback === -1 ? 'warning' : 'default'"
                        :secondary="msg.feedback !== -1"
                        @click="sendFeedback(msg, -1)"
                      >
                        👎 需优化
                      </n-button>
                    </template>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 输入区 -->
        <div class="input-bar mt-3 pt-3 border-t border-gray-200">
          <n-input
            v-model:value="questionInput"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 4 }"
            placeholder="请输入企业知识库问题（Enter 发送，Shift + Enter 换行）..."
            @keydown.enter.exact="handleEnterKey"
          />
          <div class="flex items-center justify-between mt-2">
            <div class="flex items-center gap-2 text-xs text-gray-500">
              <span>拒答阈值 τ：</span>
              <n-input-number
                v-model:value="refusalThreshold"
                size="tiny"
                :min="0"
                :max="1"
                :step="0.05"
                style="width: 90px"
              />
            </div>
            <div class="flex items-center gap-2">
              <n-button v-if="isStreaming" type="warning" size="small" @click="stopStream">停止生成</n-button>
              <n-button type="primary" :loading="isStreaming" :disabled="!questionInput.trim()" @click="handleSend">
                发送提问
              </n-button>
            </div>
          </div>
        </div>
      </n-card>

      <!-- 右侧引用溯源详情面板 -->
      <n-card
        :bordered="false"
        title="引用原文溯源与得分明细"
        size="small"
        class="citation-panel"
        content-style="overflow-y:auto;height:calc(100% - 46px);"
      >
        <template #header-extra>
          <n-tag v-if="activeCitations.length" size="small" type="info">
            共 {{ activeCitations.length }} 条依据
          </n-tag>
        </template>

        <div v-if="!activeCitation" class="text-gray-400 text-sm text-center py-12">
          点击回答中的 <b>[1] [2]</b> 角标或下方来源标签，在此高亮查看原文页码、父块上下文与各路检索分数。
        </div>

        <div v-else class="space-y-3">
          <div class="flex flex-wrap gap-1.5">
            <n-button
              v-for="cit in activeCitations"
              :key="cit.ref_index"
              size="tiny"
              :type="cit.chunk_id === activeCitation.chunk_id ? 'primary' : 'default'"
              @click="activeCitation = cit"
            >
              [{{ cit.ref_index }}] P{{ cit.page_no }}
            </n-button>
          </div>

          <ChunkDetailView
            :filename="activeCitation.filename"
            :page-no="activeCitation.page_no"
            :heading-path="activeCitation.heading_path"
            :snippet="activeCitation.snippet"
            :parent-content="activeCitation.parent_content"
            :dense-rank="activeCitation.dense_rank"
            :dense-score="activeCitation.dense_score"
            :bm25-rank="activeCitation.bm25_rank"
            :bm25-score="activeCitation.bm25_score"
            :rrf-score="activeCitation.rrf_score"
            :rerank-score="activeCitation.rerank_score"
          />
        </div>
      </n-card>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, nextTick, onActivated, onMounted, ref, watch } from 'vue';
  import { useMessage } from 'naive-ui';
  import MarkdownIt from 'markdown-it';
  import { sanitizeHtml } from '@/utils/sanitize';
  import ChunkDetailView from '../components/ChunkDetailView.vue';
  import {
    getHealth,
    listKbs,
    streamChat,
    submitQaFeedback,
    type CitationItem,
    type HealthResponse,
    type KnowledgeBaseItem,
    type RetrievalMode,
  } from '@/api/rag';

  interface ChatMessage {
    id: number;
    role: 'user' | 'assistant';
    content: string;
    sourceQuestion?: string;
    streaming?: boolean;
    statusText?: string;
    citations: CitationItem[];
    isRefused?: boolean;
    cacheHit?: boolean;
    cacheSimilarity?: number;
    rewrittenQueries?: string[];
    timingsMs?: Record<string, number>;
    model?: string;
    logId?: number;
    feedback?: -1 | 0 | 1;
  }

  const PREFS_KEY = 'huida_chat_prefs_v1';
  const HISTORY_KEY = 'huida_chat_history_v1';

  const message = useMessage();
  const canSubmitFeedback = ref(false);

  function refreshFeedbackPermission() {
    try {
      canSubmitFeedback.value = Boolean(
        localStorage.getItem('huida_admin_key') || localStorage.getItem('huida_widget_key')
      );
    } catch {
      canSubmitFeedback.value = false;
    }
  }
  const md = new MarkdownIt({ html: false, breaks: true, linkify: true });

  const kbs = ref<KnowledgeBaseItem[]>([]);
  const healthInfo = ref<HealthResponse | null>(null);
  const selectedKbIds = ref<number[]>([]);
  const retrievalMode = ref<RetrievalMode>('hybrid');
  const useRerank = ref(true);
  const useParentContext = ref(true);
  const useQueryRewrite = ref(true);
  const useSemanticCache = ref(true);
  const refusalThreshold = ref(0.58);

  const questionInput = ref('');
  const isStreaming = ref(false);
  const messages = ref<ChatMessage[]>([]);
  const scrollContainer = ref<HTMLElement | null>(null);

  const activeMsgId = ref<number | null>(null);
  const activeCitations = ref<CitationItem[]>([]);
  const activeCitation = ref<CitationItem | null>(null);
  let abortController: AbortController | null = null;
  let seq = 1;

  const sampleQuestions = [
    '可信人工智能白皮书提出了哪些核心原则？',
    '智检通设备出现故障代码时如何排查？',
    '火星表面的平均大气压是多少？（测试无答案拒答）',
  ];

  const kbOptions = computed(() =>
    kbs.value.map((kb) => ({
      label: `${kb.name} (${kb.doc_count}文档 / ${kb.chunk_count}切片)`,
      value: kb.id,
    }))
  );

  function savePreferences() {
    try {
      localStorage.setItem(
        PREFS_KEY,
        JSON.stringify({
          selectedKbIds: selectedKbIds.value,
          retrievalMode: retrievalMode.value,
          useRerank: useRerank.value,
          useParentContext: useParentContext.value,
          useQueryRewrite: useQueryRewrite.value,
          useSemanticCache: useSemanticCache.value,
          refusalThreshold: refusalThreshold.value,
        })
      );
    } catch {
      // ignore storage quota errors
    }
  }

  function saveHistory() {
    try {
      const compact = messages.value
        .filter((m) => !m.streaming)
        .slice(-30);
      localStorage.setItem(HISTORY_KEY, JSON.stringify(compact));
    } catch {
      // ignore storage errors
    }
  }

  function restorePersistedState() {
    try {
      const rawPrefs = localStorage.getItem(PREFS_KEY);
      if (rawPrefs) {
        const p = JSON.parse(rawPrefs);
        if (Array.isArray(p.selectedKbIds)) selectedKbIds.value = p.selectedKbIds;
        if (p.retrievalMode) retrievalMode.value = p.retrievalMode;
        if (typeof p.useRerank === 'boolean') useRerank.value = p.useRerank;
        if (typeof p.useParentContext === 'boolean') useParentContext.value = p.useParentContext;
        if (typeof p.useQueryRewrite === 'boolean') useQueryRewrite.value = p.useQueryRewrite;
        if (typeof p.useSemanticCache === 'boolean') useSemanticCache.value = p.useSemanticCache;
        if (typeof p.refusalThreshold === 'number') refusalThreshold.value = p.refusalThreshold;
      }
      const rawHistory = localStorage.getItem(HISTORY_KEY);
      if (rawHistory) {
        const list = JSON.parse(rawHistory);
        if (Array.isArray(list) && list.length) {
          messages.value = list;
          seq = Math.max(...list.map((m: ChatMessage) => m.id || 0), 0) + 1;
        }
      }
    } catch {
      // ignore corrupt storage
    }
  }

  watch(
    [selectedKbIds, retrievalMode, useRerank, useParentContext, useQueryRewrite, useSemanticCache, refusalThreshold],
    savePreferences,
    { deep: true }
  );

  function renderAnswerHtml(msg: ChatMessage): string {
    if (!msg.content) return '';
    const html = sanitizeHtml(md.render(msg.content));
    if (!msg.citations.length) return html;
    const validRefs = new Set(msg.citations.map((c) => c.ref_index));
    // 仅替换 HTML 标签外部且存在于 citations 中的 [N] 角标
    return html.replace(/(<[^>]+>)|\[(\d+)\]/g, (full, tag, num) => {
      if (tag) return tag;
      return validRefs.has(Number(num))
        ? `<span class="citation-badge" data-ref="${num}">[${num}]</span>`
        : full;
    });
  }

  function handleCitationClick(event: MouseEvent, msg: ChatMessage) {
    const target = event.target as HTMLElement | null;
    if (!target || !target.classList.contains('citation-badge')) return;
    const refIdx = Number(target.dataset.ref);
    const matched = msg.citations.find((c) => c.ref_index === refIdx);
    if (matched) {
      selectCitation(msg, matched);
    }
  }

  function selectCitation(msg: ChatMessage, cit: CitationItem) {
    activeMsgId.value = msg.id;
    activeCitations.value = msg.citations;
    activeCitation.value = cit;
  }

  async function scrollToBottom(force = false) {
    await nextTick();
    const el = scrollContainer.value;
    if (!el) return;
    const distanceToBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    if (force || distanceToBottom < 100) {
      el.scrollTop = el.scrollHeight;
    }
  }

  function handleEnterKey(e: KeyboardEvent) {
    if (e.isComposing || e.keyCode === 229) return;
    e.preventDefault();
    handleSend();
  }

  function askSample(q: string) {
    questionInput.value = q;
    handleSend();
  }

  function clearMessages() {
    stopStream();
    messages.value = [];
    activeMsgId.value = null;
    activeCitations.value = [];
    activeCitation.value = null;
    saveHistory();
  }

  function stopStream() {
    if (abortController) {
      abortController.abort();
      abortController = null;
    }
    isStreaming.value = false;
  }

  async function copyAnswer(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      message.success('已复制回答内容');
    } catch {
      message.warning('当前浏览器不支持剪贴板写入');
    }
  }

  function retryMessage(msg: ChatMessage) {
    if (!msg.sourceQuestion || isStreaming.value) return;
    questionInput.value = msg.sourceQuestion;
    handleSend();
  }

  async function sendFeedback(msg: ChatMessage, rating: -1 | 1) {
    if (!msg.logId) return;
    const nextRating: -1 | 0 | 1 = msg.feedback === rating ? 0 : rating;
    try {
      await submitQaFeedback(msg.logId, nextRating);
      msg.feedback = nextRating;
      saveHistory();
      if (nextRating === 1) {
        message.success('感谢反馈！已记入正向问答样本');
      } else if (nextRating === -1) {
        message.info('已记录该条待优化样本，管理员可在「评测与系统监控」一键补充学习');
      }
    } catch (err: any) {
      message.error(`反馈提交失败：${err?.message || err}`);
    }
  }

  async function handleSend() {
    const q = questionInput.value.trim();
    if (!q || isStreaming.value) return;

    questionInput.value = '';
    messages.value.push({
      id: seq++,
      role: 'user',
      content: q,
      citations: [],
    });

    const assistantMsg: ChatMessage = {
      id: seq++,
      role: 'assistant',
      content: '',
      sourceQuestion: q,
      streaming: true,
      statusText: '正在连接 RAG 引擎...',
      citations: [],
    };
    messages.value.push(assistantMsg);
    await scrollToBottom(true);

    isStreaming.value = true;
    abortController = new AbortController();

    try {
      await streamChat(
        {
          question: q,
          kb_ids: selectedKbIds.value.length ? selectedKbIds.value : null,
          retrieval_mode: retrievalMode.value,
          use_rerank: useRerank.value,
          use_parent_context: useParentContext.value,
          refusal_threshold: refusalThreshold.value,
          use_query_rewrite: useQueryRewrite.value,
          use_semantic_cache: useSemanticCache.value,
        },
        {
          onStatus(data) {
            assistantMsg.statusText = data.message;
          },
          onCitations(data) {
            assistantMsg.citations = data.citations || [];
            assistantMsg.isRefused = data.is_refused;
            assistantMsg.timingsMs = data.timings_ms;
            if (data.cache_hit !== undefined) assistantMsg.cacheHit = data.cache_hit;
            if (data.cache_similarity !== undefined) assistantMsg.cacheSimilarity = data.cache_similarity;
            if (data.rewritten_queries) assistantMsg.rewrittenQueries = data.rewritten_queries;
            if (assistantMsg.citations.length > 0) {
              activeMsgId.value = assistantMsg.id;
              activeCitations.value = assistantMsg.citations;
              activeCitation.value = assistantMsg.citations[0];
            }
          },
          onDelta(chunk) {
            assistantMsg.content += chunk;
            scrollToBottom(false);
          },
          onDone(data) {
            assistantMsg.streaming = false;
            assistantMsg.statusText = '';
            assistantMsg.isRefused = data.is_refused;
            assistantMsg.timingsMs = data.timings_ms;
            assistantMsg.model = data.model;
            assistantMsg.logId = data.log_id;
            if (data.cache_hit !== undefined) assistantMsg.cacheHit = data.cache_hit;
            if (data.cache_similarity !== undefined) assistantMsg.cacheSimilarity = data.cache_similarity;
          },
        },
        abortController.signal
      );
    } catch (err: any) {
      if (err?.name === 'AbortError') {
        if (!assistantMsg.content.trim()) {
          assistantMsg.content = '（已手动停止生成）';
        }
      } else {
        assistantMsg.content += `\n\n> 请求异常：${err?.message || err}`;
        message.error(err?.message || '问答请求失败');
      }
    } finally {
      assistantMsg.streaming = false;
      assistantMsg.statusText = '';
      isStreaming.value = false;
      abortController = null;
      saveHistory();
      await scrollToBottom(false);
    }
  }

  onActivated(() => {
    refreshFeedbackPermission();
  });

  onMounted(async () => {
    refreshFeedbackPermission();
    restorePersistedState();
    try {
      const [kbList, health] = await Promise.all([listKbs(), getHealth()]);
      kbs.value = kbList;
      healthInfo.value = health;
      const validIds = new Set(kbList.map((k) => k.id));
      selectedKbIds.value = selectedKbIds.value.filter((id) => validIds.has(id));
    } catch (err: any) {
      message.warning(`后端服务暂未连接：${err?.message || '请先启动 FastAPI 后端'}`);
    }
  });
</script>

<style scoped>
  .rag-chat-page {
    display: flex;
    flex-direction: column;
    height: calc(100vh - 126px);
    min-height: 580px;
  }

  .chat-workspace {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 380px;
    gap: 12px;
    flex: 1;
    min-height: 0;
  }

  .chat-main,
  .citation-panel {
    height: 100%;
    overflow: hidden;
  }

  .message-list {
    flex: 1;
    overflow-y: auto;
    padding-right: 6px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .empty-state {
    margin: auto;
    text-align: center;
    max-width: 600px;
    padding: 32px 16px;
  }

  .message-item {
    display: flex;
  }

  .message-item.is-user {
    justify-content: flex-end;
  }

  .message-item.is-assistant {
    justify-content: flex-start;
  }

  .message-bubble {
    max-width: 86%;
    border-radius: 10px;
    padding: 12px 14px;
    line-height: 1.65;
  }

  .is-user .message-bubble {
    background: #2080f0;
    color: #fff;
  }

  .is-assistant .message-bubble {
    background: var(--n-color-embedded, rgba(148, 163, 184, 0.08));
    border: 1px solid var(--n-border-color, #e5e7eb);
    color: var(--n-text-color, inherit);
    width: 100%;
  }

  .stage-banner {
    display: inline-flex;
    align-items: center;
    background: rgba(37, 99, 235, 0.12);
    color: #2563eb;
    padding: 4px 10px;
    border-radius: 6px;
  }

  :deep(.citation-badge) {
    display: inline-block;
    margin: 0 2px;
    padding: 0 5px;
    font-size: 12px;
    font-weight: 600;
    color: #1d4ed8;
    background: #dbeafe;
    border-radius: 4px;
    cursor: pointer;
  }

  :deep(.citation-badge:hover) {
    background: #2563eb;
    color: #fff;
  }

  :deep(.markdown-body p) {
    margin: 0.35em 0;
  }

  :deep(.markdown-body ul),
  :deep(.markdown-body ol) {
    padding-left: 1.4em;
    margin: 0.4em 0;
  }

  :deep(.markdown-body table) {
    border-collapse: collapse;
    width: 100%;
    margin: 8px 0;
    font-size: 13px;
  }

  :deep(.markdown-body th),
  :deep(.markdown-body td) {
    border: 1px solid #d1d5db;
    padding: 4px 8px;
  }

  :deep(.markdown-body pre) {
    background: #0f172a;
    color: #e2e8f0;
    padding: 10px 12px;
    border-radius: 6px;
    overflow-x: auto;
    font-size: 12.5px;
    margin: 6px 0;
  }

  :deep(.markdown-body code) {
    background: #e2e8f0;
    color: #0f172a;
    padding: 1px 4px;
    border-radius: 4px;
    font-size: 12.5px;
  }

  :deep(.markdown-body pre code) {
    background: transparent;
    color: inherit;
    padding: 0;
  }

  :deep(.markdown-body blockquote) {
    border-left: 3px solid #94a3b8;
    padding-left: 10px;
    color: #475569;
    margin: 6px 0;
  }

  @media (max-width: 1080px) {
    .rag-chat-page {
      height: auto;
    }
    .chat-workspace {
      grid-template-columns: 1fr;
    }
    .chat-main {
      min-height: 520px;
    }
    .citation-panel {
      height: 360px;
    }
  }
</style>
