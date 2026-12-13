<template>
  <!-- uni-app Vue 3 跨端客服组件（独立单文件版）：一套代码编译至微信小程序 / H5 / iOS & Android App -->
  <view class="huida-container">
    <scroll-view
      class="huida-messages"
      scroll-y
      :scroll-into-view="scrollAnchor"
      scroll-with-animation
    >
      <view v-if="messages.length === 0" class="huida-welcome">
        <text class="huida-title">{{ displayTitle }}</text>
        <text class="huida-desc">{{ displayWelcome }}</text>
        <view v-if="suggestedQuestions.length" class="huida-suggest-list">
          <text
            v-for="(q, idx) in suggestedQuestions"
            :key="idx"
            class="huida-chip"
            @tap="ask(q)"
          >
            {{ q }}
          </text>
        </view>
      </view>

      <view
        v-for="msg in messages"
        :id="`huida-s-msg-${msg.id}`"
        :key="msg.id"
        class="huida-row"
        :class="msg.role === 'user' ? 'is-user' : 'is-bot'"
      >
        <view class="huida-bubble">
          <text user-select>{{ msg.content }}</text>

          <view v-if="msg.isRefused && showHandoff" class="huida-handoff">
            <text class="huida-handoff-tip">未命中确切答案，建议转接人工专员：</text>
            <button
              v-if="useWechatContact"
              class="huida-handoff-btn"
              open-type="contact"
              @tap="emitHandoff(msg)"
            >
              {{ handoffText }}
            </button>
            <button v-else class="huida-handoff-btn" @tap="emitHandoff(msg)">
              {{ handoffText }}
            </button>
          </view>

          <view v-if="msg.role === 'assistant' && msg.logId && !msg.isRefused" class="huida-actions">
            <text class="huida-act-btn" @tap="copyText(msg.content)">复制</text>
            <text
              class="huida-act-btn"
              :class="{ 'is-active': msg.feedback === 1 }"
              @tap="sendFeedback(msg, 1)"
            >
              👍 有用
            </text>
            <text
              class="huida-act-btn"
              :class="{ 'is-active': msg.feedback === -1 }"
              @tap="sendFeedback(msg, -1)"
            >
              👎 没解决
            </text>
          </view>

          <view v-if="msg.citations && msg.citations.length" class="huida-citations">
            <text class="huida-cit-label">引用来源（{{ msg.citations.length }}）：</text>
            <view
              v-for="c in msg.citations"
              :key="c.ref_index"
              class="huida-cit-item"
              @tap="emit('citation-click', c)"
            >
              <text>[{{ c.ref_index }}] {{ c.filename }} · 第{{ c.page_no }}页</text>
            </view>
          </view>
        </view>
      </view>
      <view id="huida-s-bottom" style="height: 16rpx;" />
    </scroll-view>

    <view class="huida-input-bar">
      <input
        v-model="question"
        class="huida-input"
        confirm-type="send"
        :disabled="sending"
        placeholder="请输入要咨询的问题..."
        @confirm="handleSend"
      />
      <button class="huida-btn" :loading="sending" :disabled="sending || !question.trim()" @tap="handleSend">
        发送
      </button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';

declare const uni: any;

interface Props {
  /** 后端或 Phase 2 Spring Boot 网关地址，如 https://rag.example.com 或 https://rag.example.com/api/v1 */
  apiBase: string;
  kbIds?: number[];
  widgetKey?: string;
  bearerToken?: string;
  userId?: string;
  extraContext?: string;
  maxPerDoc?: number;
  title?: string;
  welcome?: string;
  showHandoff?: boolean;
  handoffText?: string;
  useWechatContact?: boolean;
}

const props = withDefaults(defineProps<Props>(), {
  kbIds: () => [],
  userId: 'uni_app_client',
  extraContext: '',
  maxPerDoc: 3,
  title: '',
  welcome: '',
  showHandoff: true,
  handoffText: '转人工客服',
  useWechatContact: false,
});

const emit = defineEmits(['reply', 'refused', 'handoff', 'citation-click', 'feedback']);

interface MsgItem {
  id: number;
  role: 'user' | 'assistant';
  question?: string;
  content: string;
  isRefused?: boolean;
  refusalReason?: string;
  logId?: number;
  feedback?: -1 | 0 | 1;
  citations?: Array<{ ref_index: number; filename: string; page_no: number; snippet: string }>;
}

const question = ref('');
const sending = ref(false);
const scrollAnchor = ref('huida-s-bottom');
const messages = ref<MsgItem[]>([]);
const remoteConfig = ref<Record<string, any>>({});
let seq = 1;

const displayTitle = computed(() => props.title || remoteConfig.value.title || '企业知识库智能助手');
const displayWelcome = computed(
  () =>
    props.welcome ||
    remoteConfig.value.welcome ||
    '您好，可为您解答企业产品手册、规章制度与常见故障问题（附来源页码）。',
);
const suggestedQuestions = computed<string[]>(() => remoteConfig.value.suggested_questions || []);

function buildApiUrl(path: string): string {
  const base = props.apiBase.replace(/\/+$/, '');
  const cleanPath = path.startsWith('/') ? path : `/${path}`;
  if (base.endsWith('/api/v1') || base.endsWith('/api/gateway')) {
    return `${base}${cleanPath}`;
  }
  return `${base}/api/v1${cleanPath}`;
}

function buildHeaders() {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (props.widgetKey) headers['X-Widget-Key'] = props.widgetKey;
  if (props.bearerToken) headers.Authorization = `Bearer ${props.bearerToken}`;
  return headers;
}

function scrollToBottom() {
  scrollAnchor.value = '';
  setTimeout(() => {
    scrollAnchor.value = 'huida-s-bottom';
  }, 40);
}

function emitHandoff(msg: MsgItem) {
  emit('handoff', {
    question: msg.question || '',
    reason: msg.refusalReason || 'user_request',
    userId: props.userId,
  });
}

function copyText(text: string) {
  if (!text) return;
  uni.setClipboardData?.({
    data: text,
    success: () => uni.showToast?.({ title: '已复制', icon: 'none' }),
  });
}

function sendFeedback(msg: MsgItem, rating: -1 | 1) {
  if (!msg.logId) return;
  const next: -1 | 0 | 1 = msg.feedback === rating ? 0 : rating;
  msg.feedback = next;
  uni.request({
    url: buildApiUrl(`/logs/${msg.logId}/feedback`),
    method: 'POST',
    header: buildHeaders(),
    data: { rating: next, note: '' },
    success() {
      emit('feedback', { logId: msg.logId, rating: next, question: msg.question });
    },
  });
}

function ask(text: string) {
  const q = String(text || '').trim();
  if (!q || sending.value) return;
  sending.value = true;

  messages.value.push({ id: seq++, role: 'user', content: q });
  const botMsg: MsgItem = {
    id: seq++,
    role: 'assistant',
    question: q,
    content: '正在检索知识库...',
    feedback: 0,
  };
  messages.value.push(botMsg);
  scrollToBottom();

  const fullQuestion = props.extraContext ? `[业务上下文: ${props.extraContext}] ${q}` : q;
  const targetKbs =
    props.kbIds && props.kbIds.length ? props.kbIds : remoteConfig.value.default_kb_ids || null;

  // 微信小程序 / App 端统一走同步 /chat（兼容全部基础库与 HTTPS 域名白名单）
  uni.request({
    url: buildApiUrl('/chat'),
    method: 'POST',
    header: buildHeaders(),
    timeout: 60000,
    data: {
      question: fullQuestion,
      kb_ids: targetKbs,
      retrieval_mode: 'hybrid',
      use_rerank: true,
      use_parent_context: true,
      use_query_rewrite: true,
      use_semantic_cache: true,
      max_per_doc: props.maxPerDoc,
      user_id: props.userId,
    },
    success(res: any) {
      if (res.statusCode >= 200 && res.statusCode < 300 && res.data) {
        botMsg.content = res.data.answer || '暂未获取到有效回答。';
        botMsg.citations = res.data.citations || [];
        botMsg.logId = res.data.log_id;
        botMsg.isRefused = Boolean(res.data.is_refused);
        botMsg.refusalReason = res.data.refusal_reason || '';
        emit('reply', res.data);
        if (botMsg.isRefused) emit('refused', res.data);
      } else {
        const detail = res.data?.detail || `HTTP ${res.statusCode}`;
        botMsg.content = `请求失败（${detail}），请稍后重试。`;
        botMsg.isRefused = true;
        botMsg.refusalReason = String(detail);
      }
    },
    fail(err: any) {
      botMsg.content = `网络异常：${err?.errMsg || '请检查小程序合法域名配置'}`;
      botMsg.isRefused = true;
      botMsg.refusalReason = err?.errMsg || 'network_error';
    },
    complete() {
      sending.value = false;
      scrollToBottom();
    },
  });
}

function handleSend() {
  const q = question.value.trim();
  if (!q || sending.value) return;
  question.value = '';
  ask(q);
}

onMounted(() => {
  uni.request({
    url: buildApiUrl('/widget/config'),
    method: 'GET',
    header: buildHeaders(),
    timeout: 15000,
    success(res: any) {
      if (res.statusCode >= 200 && res.statusCode < 300 && res.data) {
        remoteConfig.value = res.data;
      }
    },
  });
});

defineExpose({ ask });
</script>

<style scoped>
.huida-container { display: flex; flex-direction: column; height: 100vh; background: #f8fafc; }
.huida-messages { flex: 1; padding: 24rpx; box-sizing: border-box; }
.huida-welcome { padding: 48rpx 24rpx; text-align: center; }
.huida-title { display: block; font-size: 34rpx; font-weight: 600; color: #0f172a; margin-bottom: 12rpx; }
.huida-desc { font-size: 26rpx; color: #64748b; }
.huida-suggest-list { display: flex; flex-wrap: wrap; justify-content: center; gap: 12rpx; margin-top: 24rpx; }
.huida-chip { padding: 10rpx 18rpx; font-size: 24rpx; color: #1d4ed8; background: #eff6ff; border: 1rpx solid #bfdbfe; border-radius: 999rpx; }
.huida-row { display: flex; margin-bottom: 24rpx; }
.huida-row.is-user { justify-content: flex-end; }
.huida-row.is-bot { justify-content: flex-start; }
.huida-bubble { max-width: 84%; padding: 20rpx 24rpx; border-radius: 16rpx; font-size: 28rpx; line-height: 1.6; word-break: break-word; }
.is-user .huida-bubble { background: #2080f0; color: #fff; }
.is-bot .huida-bubble { background: #fff; color: #1e293b; border: 1rpx solid #e2e8f0; }
.huida-handoff { margin-top: 16rpx; padding: 14rpx; background: #fff7ed; border: 1rpx solid #fed7aa; border-radius: 12rpx; }
.huida-handoff-tip { display: block; font-size: 23rpx; color: #9a3412; margin-bottom: 10rpx; }
.huida-handoff-btn { height: 58rpx; line-height: 58rpx; font-size: 24rpx; background: #ea580c; color: #fff; border-radius: 28rpx; border: none; }
.huida-actions { display: flex; gap: 12rpx; margin-top: 14rpx; }
.huida-act-btn { padding: 4rpx 14rpx; font-size: 22rpx; color: #64748b; background: #f8fafc; border: 1rpx solid #e2e8f0; border-radius: 999rpx; }
.huida-act-btn.is-active { color: #2080f0; border-color: #2080f0; background: #eff6ff; }
.huida-citations { margin-top: 16rpx; padding-top: 12rpx; border-top: 1rpx dashed #e2e8f0; font-size: 22rpx; color: #475569; }
.huida-cit-label { font-weight: 600; }
.huida-cit-item { margin-top: 6rpx; color: #1d4ed8; }
.huida-input-bar { display: flex; align-items: center; gap: 16rpx; padding: 16rpx 24rpx calc(16rpx + env(safe-area-inset-bottom)); background: #fff; border-top: 1rpx solid #e2e8f0; }
.huida-input { flex: 1; height: 72rpx; padding: 0 20rpx; background: #f1f5f9; border-radius: 12rpx; font-size: 28rpx; }
.huida-btn { height: 72rpx; line-height: 72rpx; padding: 0 28rpx; background: #2080f0; color: #fff; font-size: 28rpx; border-radius: 12rpx; }
</style>
