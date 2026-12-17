<template>
  <div class="ai-chat-widget-container" :class="{ 'theme-dark': resolvedTheme === 'dark' }" :style="launcherStyle">
    <!-- Chat Bubble Trigger -->
    <ChatLauncher
      :isOpen="isOpen"
      :icon="launcherIcon"
      @toggle="toggleChat"
    />

    <!-- Chat Window -->
    <div v-if="isOpen" class="chat-window">
      <ChatHeader
        :title="title || 'Huida 企业知识库助手'"
        :newSessionText="t('newSession')"
        @close="toggleChat"
        @clearSession="clearSession"
      />

      <ChatMessageList
        ref="messagesListRef"
        :messages="messages"
        :isLoading="isLoading"
        :isStreaming="isStreaming"
        :sourcesTitle="t('sources')"
      />

      <ChatInput
        v-model="inputMessage"
        v-model:isDeepThinking="isDeepThinkingEnabled"
        :isLoading="isLoading"
        :placeholder="t('placeholder')"
        :sendText="t('send')"
        :deepThinkingText="t('deepThinking')"
        @send="handleSend"
        @stop="abortActive"
      />

      <div class="chat-footer" v-if="contactConfig.enabled">
        <div class="contact-text-wrapper">
          <button class="contact-link-btn" type="button" @click="openContact">
            {{ contactConfig.label || t('contactHuman') }}
          </button>
        </div>
      </div>

      <!-- Contact Modal Overlay (inside Shadow DOM, never leaks to host document.body) -->
      <ContactModal
        :show="showContactTip"
        :config="contactConfig"
        :status="contactStatus"
        :error-message="contactErrorMessage"
        @close="closeContact"
        @submit="handleContactSubmit"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, nextTick } from 'vue';
import { t, setLanguage } from './i18n';
import { useHuidaChat } from './composables/useHuidaChat';
import ChatLauncher from './components/ChatLauncher.vue';
import ChatHeader from './components/ChatHeader.vue';
import ChatMessageList from './components/ChatMessageList.vue';
import ChatInput from './components/ChatInput.vue';
import ContactModal from './components/ContactModal.vue';

const props = defineProps<{
  contactUrl?: string;
  apiEndpoint?: string;
  widgetKey?: string;
  bearerToken?: string;
  kbIds?: number[];
  title?: string;
  theme?: 'light' | 'dark' | 'auto';
  language?: 'zh' | 'en' | 'auto';
  launcherIcon?: string;
  launcherStyle?: Record<string, string>;
  contactSupport?: {
    enabled?: boolean;
    type?: 'text' | 'img' | 'form';
    content?: string;
    label?: string;
    title?: string;
    hint?: string;
  };
}>();

const resolvedTheme = computed<'light' | 'dark'>(() => {
  if (props.theme === 'dark') return 'dark';
  if (props.theme === 'light') return 'light';
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
    return 'dark';
  }
  return 'light';
});

const contactConfig = computed(() => {
  if (props.contactUrl && !props.contactSupport) {
    return {
      enabled: true,
      type: 'text' as const,
      content: props.contactUrl,
      label: t('contactHuman')
    };
  }
  const defaults = {
    enabled: true,
    type: 'text' as const,
    content: '#',
    label: t('contactHuman')
  };
  if (!props.contactSupport) return defaults;
  return { ...defaults, ...props.contactSupport } as {
    enabled: boolean;
    type: 'text' | 'img' | 'form';
    content: string;
    label: string;
    title?: string;
    hint?: string;
  };
});

const isOpen = ref(false);
const showContactTip = ref(false);
const contactStatus = ref<'idle' | 'submitting' | 'success' | 'error'>('idle');
const contactErrorMessage = ref('');
const inputMessage = ref('');
const messagesListRef = ref<InstanceType<typeof ChatMessageList> | null>(null);

const {
  messages,
  isLoading,
  isStreaming,
  isDeepThinkingEnabled,
  sendMessage,
  initSession,
  clearSession,
  abortActive,
  submitContact
} = useHuidaChat({
  getApiEndpoint: () => props.apiEndpoint,
  getWidgetKey: () => props.widgetKey,
  getBearerToken: () => props.bearerToken,
  getKbIds: () => props.kbIds,
  getInitialMessage: () => t('greeting'),
  onScrollToBottom: () => messagesListRef.value?.scrollToBottom()
});

const toggleChat = () => {
  isOpen.value = !isOpen.value;
  if (isOpen.value) {
    nextTick(() => {
      messagesListRef.value?.scrollToBottom();
    });
  }
};

const handleSend = () => {
  if (inputMessage.value.trim()) {
    sendMessage(inputMessage.value.trim());
    inputMessage.value = '';
  }
};

const openContact = () => {
  contactStatus.value = 'idle';
  contactErrorMessage.value = '';
  showContactTip.value = true;
};

const closeContact = () => {
  showContactTip.value = false;
  if (contactStatus.value === 'success') {
    contactStatus.value = 'idle';
  }
};

const handleContactSubmit = async (payload: {
  name: string;
  contact: string;
  message: string;
  consent: boolean;
  website: string;
}) => {
  contactStatus.value = 'submitting';
  contactErrorMessage.value = '';
  try {
    await submitContact(payload);
    contactStatus.value = 'success';
  } catch {
    contactStatus.value = 'error';
    contactErrorMessage.value = t('contactError');
  }
};

onMounted(() => {
  const lang = props.language && props.language !== 'auto' ? props.language : navigator.language;
  setLanguage(lang);
  initSession();
});
</script>

<style scoped>
.ai-chat-widget-container {
  --huida-surface: #f8f9fa;
  --huida-card-bg: #ffffff;
  --huida-text: #1f2937;
  --huida-border: #e5e7eb;
  --huida-accent: #2563eb;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
  position: fixed;
  bottom: 20px;
  right: 20px;
  z-index: 9999;
}

.ai-chat-widget-container.theme-dark {
  --huida-surface: #0f172a;
  --huida-card-bg: #1e293b;
  --huida-text: #f1f5f9;
  --huida-border: #334155;
  --huida-accent: #3b82f6;
}

.chat-window {
  width: 360px;
  height: 520px;
  background: #ffffff;
  color: #1f2937;
  border-radius: 12px;
  box-shadow: 0 8px 28px rgba(15, 23, 42, 0.22);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  animation: slideIn 0.25s ease-out;
}

.theme-dark .chat-window {
  background: #111827;
  color: #f3f4f6;
  border: 1px solid #374151;
}

.theme-dark .chat-footer {
  background: #1f2937;
  border-top-color: #374151;
}

.theme-dark .contact-link-btn {
  color: #60a5fa;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateY(16px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.chat-footer {
  padding: 10px;
  background: #f8f9fa;
  border-top: 1px solid #eee;
  text-align: center;
}

.contact-link-btn {
  background: none;
  border: none;
  color: #2563eb;
  text-decoration: underline;
  cursor: pointer;
  font-size: 12px;
  padding: 0;
}

.contact-link-btn:hover {
  color: #1d4ed8;
}
</style>
