<template>
  <view class="huida-root">
    <!-- 悬浮球触发按钮（仅 mode === 'float' 时显示） -->
    <view
      v-if="mode === 'float' && !panelOpen"
      class="huida-fab"
      :style="{ background: primaryColor }"
      @tap="open"
    >
      <text class="huida-fab-icon">客</text>
      <text class="huida-fab-label">{{ floatLabel }}</text>
    </view>

    <!-- 悬浮遮罩层 -->
    <view v-if="mode === 'float' && panelOpen" class="huida-mask" @tap="close" />

    <!-- 主聊天容器（inline 直接渲染，float 居中底部弹出抽屉） -->
    <view
      v-if="mode === 'inline' || panelOpen"
      class="huida-panel"
      :class="{ 'huida-panel--float': mode === 'float' }"
    >
      <!-- 顶部栏 -->
      <view class="huida-header" :style="{ background: primaryColor }">
        <view class="huida-header-left">
          <text class="huida-title">{{ displayTitle }}</text>
          <text class="huida-subtitle">RAG 知识库驱动 · 附原文溯源</text>
        </view>
        <view class="huida-header-actions">
          <text class="huida-action" @tap="clearMessages">清空</text>
          <text v-if="mode === 'float'" class="huida-action huida-close" @tap="close">✕</text>
        </view>
      </view>

      <!-- 消息列表 -->
      <scroll-view
        scroll-y
        class="huida-messages"
        :scroll-into-view="scrollAnchor"
        scroll-with-animation
      >
        <view
          v-for="msg in messages"
          :id="`huida-msg-${msg.id}`"
          :key="msg.id"
          class="huida-row"
          :class="msg.role === 'user' ? 'huida-row--user' : 'huida-row--bot'"
        >
          <view
            class="huida-bubble"
            :class="msg.role === 'user' ? 'huida-bubble--user' : 'huida-bubble--bot'"
            :style="msg.role === 'user' ? { background: primaryColor } : {}"
          >
            <text selectable class="huida-text">{{ msg.content }}</text>

            <!-- 拒答自动转人工引导卡片 -->
            <view v-if="msg.isRefused && showHandoff" class="huida-handoff-box">
              <text class="huida-handoff-tip">知识库暂未收录该问题，建议转接人工客服处理：</text>
              <!-- 微信小程序可直接配置 open-type="contact" 唤起官方客服 -->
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

            <!-- 反馈与复制按钮 -->
            <view v-if="msg.role === 'bot' && msg.logId && !msg.isRefused" class="huida-fb-bar">
              <text class="huida-fb-btn" @tap="copyText(msg.content)">复制</text>
              <text
                class="huida-fb-btn"
                :class="{ 'is-active': msg.feedback === 1 }"
                @tap="sendFeedback(msg, 1)"
              >
                👍 有用
              </text>
              <text
                class="huida-fb-btn"
                :class="{ 'is-active': msg.feedback === -1 }"
                @tap="sendFeedback(msg, -1)"
              >
                👎 没解决
              </text>
            </view>

            <!-- 引用原文折叠面板 -->
            <view v-if="msg.citations && msg.citations.length" class="huida-cite-wrap">
              <text class="huida-cite-toggle" @tap="toggleCitations(msg.id)">
                {{ expandedCites[msg.id] ? '收起参考来源 ▲' : `查看 ${msg.citations.length} 条参考来源 ▼` }}
              </text>
              <view v-if="expandedCites[msg.id]" class="huida-cite-list">
                <view
                  v-for="(c, cIdx) in msg.citations"
                  :key="`${msg.id}-${c.ref_index || c.index || cIdx}`"
                  class="huida-cite-item"
                  @tap="onCitationTap(c)"
                >
                  <text class="huida-cite-head">
                    [{{ c.ref_index || c.index || cIdx + 1 }}] {{ c.filename || c.doc_name }} · 第 {{ c.page_no || '-' }} 页
                  </text>
                  <text v-if="c.snippet" class="huida-cite-snippet">{{ c.snippet }}</text>
                </view>
              </view>
            </view>
          </view>
        </view>

        <!-- 推荐问题快捷区（仅初始欢迎态显示） -->
        <view v-if="messages.length <= 1 && suggestedQuestions.length" class="huida-suggests">
          <text class="huida-suggest-title">您可以这样问我：</text>
          <view class="huida-suggest-list">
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

        <view id="huida-bottom-anchor" style="height: 16rpx;" />
      </scroll-view>

      <!-- 底部输入栏 -->
      <view class="huida-footer">
        <input
          v-model="inputText"
          class="huida-input"
          type="text"
          confirm-type="send"
          :disabled="sending"
          :placeholder="placeholder"
          @confirm="handleSend"
        />
        <button
          class="huida-send-btn"
          :style="{ background: primaryColor }"
          :loading="sending"
          :disabled="sending || !inputText.trim()"
          @tap="handleSend"
        >
          发送
        </button>
      </view>
    </view>
  </view>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { UniHuidaClient } from '../../js_sdk/huida-client.js';

const props = defineProps({
  baseUrl: { type: String, required: true },
  kbIds: { type: Array, default: () => [] },
  widgetKey: { type: String, default: '' },
  bearerToken: { type: String, default: '' },
  userId: { type: String, default: 'uni-visitor' },
  title: { type: String, default: '' },
  welcome: { type: String, default: '' },
  placeholder: { type: String, default: '请输入您想咨询的问题...' },
  mode: { type: String, default: 'inline' }, // 'inline' | 'float'
  floatLabel: { type: String, default: '客服' },
  primaryColor: { type: String, default: '#1677ff' },
  enableStream: { type: Boolean, default: false },
  showHandoff: { type: Boolean, default: true },
  handoffText: { type: String, default: '转人工客服' },
  useWechatContact: { type: Boolean, default: false },
  maxPerDoc: { type: Number, default: 3 },
  extraContext: { type: String, default: '' },
});

const emit = defineEmits(['reply', 'refused', 'handoff', 'citation-click', 'feedback']);

const client = new UniHuidaClient({
  baseUrl: props.baseUrl,
  widgetKey: props.widgetKey,
  bearerToken: props.bearerToken,
});

watch(
  () => [props.widgetKey, props.bearerToken],
  ([wk, bt]) => client.setAuth({ widgetKey: wk, bearerToken: bt }),
);

const panelOpen = ref(props.mode !== 'float');
const sending = ref(false);
const inputText = ref('');
const scrollAnchor = ref('huida-bottom-anchor');
const remoteConfig = ref({});
const expandedCites = reactive({});
const messages = ref([]);

const displayTitle = computed(() => props.title || remoteConfig.value.title || '企业知识库智能客服');
const displayWelcome = computed(
  () => props.welcome || remoteConfig.value.welcome || '您好！请问有什么可以帮您？',
);
const suggestedQuestions = computed(() => remoteConfig.value.suggested_questions || []);

function initWelcome() {
  messages.value = [
    {
      id: `welcome-${Date.now()}`,
      role: 'bot',
      content: displayWelcome.value,
      citations: [],
      isRefused: false,
    },
  ];
}

function scrollToBottom() {
  scrollAnchor.value = '';
  setTimeout(() => {
    scrollAnchor.value = 'huida-bottom-anchor';
  }, 40);
}

function open() {
  panelOpen.value = true;
  scrollToBottom();
}

function close() {
  panelOpen.value = false;
}

function clearMessages() {
  initWelcome();
}

function toggleCitations(msgId) {
  expandedCites[msgId] = !expandedCites[msgId];
}

function onCitationTap(citation) {
  emit('citation-click', citation);
}

function emitHandoff(msg) {
  emit('handoff', {
    question: msg.question || '',
    reason: msg.refusalReason || 'user_request',
    userId: props.userId,
  });
}

function copyText(text) {
  if (!text || typeof uni === 'undefined') return;
  uni.setClipboardData?.({
    data: text,
    success: () => uni.showToast?.({ title: '已复制', icon: 'none' }),
  });
}

async function sendFeedback(msg, rating) {
  if (!msg.logId) return;
  const next = msg.feedback === rating ? 0 : rating;
  msg.feedback = next;
  try {
    await client.submitFeedback(msg.logId, next);
    emit('feedback', { logId: msg.logId, rating: next, question: msg.question });
  } catch (_err) {
    // ignore feedback failure
  }
}

async function ask(text) {
  const q = String(text || '').trim();
  if (!q || sending.value) return;
  if (props.mode === 'float') panelOpen.value = true;

  const userMsgId = `u-${Date.now()}`;
  messages.value.push({ id: userMsgId, role: 'user', content: q });

  const botMsgId = `b-${Date.now() + 1}`;
  const botMsg = reactive({
    id: botMsgId,
    role: 'bot',
    question: q,
    content: '正在检索知识库...',
    citations: [],
    isRefused: false,
    refusalReason: '',
    logId: null,
    feedback: 0,
  });
  messages.value.push(botMsg);
  scrollToBottom();

  sending.value = true;
  const fullQuestion = props.extraContext ? `[业务上下文: ${props.extraContext}] ${q}` : q;
  const payload = {
    question: fullQuestion,
    kb_ids: props.kbIds && props.kbIds.length ? props.kbIds : remoteConfig.value.default_kb_ids || [1],
    retrieval_mode: 'hybrid',
    use_rerank: true,
    use_parent_context: true,
    use_query_rewrite: true,
    use_semantic_cache: true,
    max_per_doc: props.maxPerDoc,
    user_id: props.userId,
  };

  try {
    if (props.enableStream) {
      let streamedText = '';
      await client.chatStreamOrFallback(payload, {
        onCitations: (cites) => {
          botMsg.citations = cites;
        },
        onDelta: (chunk) => {
          streamedText += chunk;
          botMsg.content = streamedText;
          scrollToBottom();
        },
        onDone: (done) => {
          if (!streamedText && done.answer) botMsg.content = done.answer;
          botMsg.logId = done.log_id || null;
          botMsg.isRefused = Boolean(done.is_refused);
          botMsg.refusalReason = done.refusal_reason || '';
          emit('reply', done);
          if (botMsg.isRefused) emit('refused', done);
        },
      });
    } else {
      const data = await client.chatSync(payload);
      botMsg.content = data.answer || '暂未获取到回答，请稍后再试。';
      botMsg.citations = data.citations || [];
      botMsg.logId = data.log_id || null;
      botMsg.isRefused = Boolean(data.is_refused);
      botMsg.refusalReason = data.refusal_reason || '';
      emit('reply', data);
      if (botMsg.isRefused) emit('refused', data);
    }
  } catch (err) {
    botMsg.content = `服务暂时繁忙：${err?.message || '请稍后重试'}`;
    botMsg.isRefused = true;
    botMsg.refusalReason = err?.message || 'request_error';
  } finally {
    sending.value = false;
    scrollToBottom();
  }
}

function handleSend() {
  const q = inputText.value.trim();
  if (!q) return;
  inputText.value = '';
  ask(q);
}

onMounted(async () => {
  initWelcome();
  try {
    const cfg = await client.fetchConfig();
    remoteConfig.value = cfg || {};
    if (messages.value.length === 1 && messages.value[0].id.startsWith('welcome-')) {
      messages.value[0].content = displayWelcome.value;
    }
  } catch (_err) {
    // 远程配置拉取失败时静默使用 props 默认值
  }
});

defineExpose({ open, close, ask, clearMessages });
</script>

<style scoped>
.huida-fab {
  position: fixed;
  right: 32rpx;
  bottom: 120rpx;
  z-index: 998;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 108rpx;
  height: 108rpx;
  border-radius: 50%;
  color: #ffffff;
  box-shadow: 0 10rpx 28rpx rgba(22, 119, 255, 0.35);
}
.huida-fab-icon {
  font-size: 36rpx;
  font-weight: 700;
  line-height: 1.1;
}
.huida-fab-label {
  font-size: 20rpx;
  opacity: 0.92;
}
.huida-mask {
  position: fixed;
  inset: 0;
  z-index: 999;
  background: rgba(0, 0, 0, 0.42);
}
.huida-panel {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  min-height: 760rpx;
  background: #f5f7fa;
  border-radius: 16rpx;
  overflow: hidden;
}
.huida-panel--float {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 1000;
  height: 82vh;
  border-radius: 28rpx 28rpx 0 0;
}
.huida-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 24rpx 28rpx;
  color: #ffffff;
}
.huida-header-left {
  display: flex;
  flex-direction: column;
}
.huida-title {
  font-size: 32rpx;
  font-weight: 600;
}
.huida-subtitle {
  margin-top: 4rpx;
  font-size: 22rpx;
  opacity: 0.85;
}
.huida-header-actions {
  display: flex;
  align-items: center;
  gap: 24rpx;
}
.huida-action {
  font-size: 26rpx;
  opacity: 0.92;
}
.huida-close {
  font-size: 32rpx;
}
.huida-messages {
  flex: 1;
  padding: 24rpx;
  box-sizing: border-box;
  overflow: hidden;
}
.huida-row {
  display: flex;
  margin-bottom: 22rpx;
}
.huida-row--user {
  justify-content: flex-end;
}
.huida-row--bot {
  justify-content: flex-start;
}
.huida-bubble {
  max-width: 82%;
  padding: 20rpx 24rpx;
  border-radius: 20rpx;
  font-size: 28rpx;
  line-height: 1.65;
  word-break: break-word;
}
.huida-bubble--user {
  color: #ffffff;
  border-bottom-right-radius: 6rpx;
}
.huida-bubble--bot {
  background: #ffffff;
  color: #1f2329;
  border-bottom-left-radius: 6rpx;
  box-shadow: 0 2rpx 10rpx rgba(0, 0, 0, 0.05);
}
.huida-handoff-box {
  margin-top: 18rpx;
  padding: 16rpx;
  background: #fff7e6;
  border: 1rpx solid #ffd591;
  border-radius: 12rpx;
}
.huida-handoff-tip {
  display: block;
  font-size: 24rpx;
  color: #ad6800;
  margin-bottom: 12rpx;
}
.huida-handoff-btn {
  height: 60rpx;
  line-height: 60rpx;
  font-size: 24rpx;
  background: #fa8c16;
  color: #ffffff;
  border-radius: 30rpx;
  border: none;
}
.huida-fb-bar {
  display: flex;
  gap: 12rpx;
  margin-top: 14rpx;
}
.huida-fb-btn {
  padding: 4rpx 14rpx;
  font-size: 22rpx;
  color: #64748b;
  background: #f8fafc;
  border: 1rpx solid #e2e8f0;
  border-radius: 999rpx;
}
.huida-fb-btn.is-active {
  color: #1677ff;
  border-color: #1677ff;
  background: #eff6ff;
}
.huida-cite-wrap {
  margin-top: 16rpx;
  padding-top: 12rpx;
  border-top: 1rpx solid #eef0f4;
}
.huida-cite-toggle {
  font-size: 24rpx;
  color: #1677ff;
}
.huida-cite-list {
  margin-top: 10rpx;
}
.huida-cite-item {
  padding: 12rpx;
  margin-bottom: 10rpx;
  background: #f7f9fc;
  border-radius: 10rpx;
}
.huida-cite-head {
  display: block;
  font-size: 23rpx;
  font-weight: 600;
  color: #334155;
}
.huida-cite-snippet {
  display: block;
  margin-top: 6rpx;
  font-size: 22rpx;
  color: #64748b;
  line-height: 1.5;
}
.huida-suggests {
  margin-top: 12rpx;
}
.huida-suggest-title {
  display: block;
  font-size: 24rpx;
  color: #86909c;
  margin-bottom: 12rpx;
}
.huida-suggest-list {
  display: flex;
  flex-wrap: wrap;
  gap: 14rpx;
}
.huida-chip {
  padding: 12rpx 20rpx;
  font-size: 24rpx;
  color: #1677ff;
  background: #ffffff;
  border: 1rpx solid #d6e4ff;
  border-radius: 999rpx;
}
.huida-footer {
  display: flex;
  align-items: center;
  gap: 16rpx;
  padding: 18rpx 20rpx calc(18rpx + env(safe-area-inset-bottom));
  background: #ffffff;
  border-top: 1rpx solid #ebeef5;
}
.huida-input {
  flex: 1;
  height: 76rpx;
  padding: 0 24rpx;
  font-size: 28rpx;
  background: #f5f7fa;
  border-radius: 38rpx;
}
.huida-send-btn {
  height: 76rpx;
  line-height: 76rpx;
  padding: 0 32rpx;
  font-size: 28rpx;
  color: #ffffff;
  border-radius: 38rpx;
  border: none;
}
</style>
