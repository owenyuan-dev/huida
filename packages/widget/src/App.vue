<template>
  <div class="ai-chat-widget-container" :style="launcherStyle">
    <!-- Chat Bubble Trigger -->
    <ChatLauncher 
      :isOpen="isOpen" 
      :icon="launcherIcon" 
      @toggle="toggleChat" 
    />

    <!-- Chat Window -->
    <div v-if="isOpen" class="chat-window">
      <ChatHeader 
        :title="title" 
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
      />

      <div class="chat-footer" v-if="contactConfig.enabled">
        <div class="contact-text-wrapper">
          <button class="contact-link-btn" @click="showContactTip = true">
            {{ contactConfig.label || t('contactHuman') }}
          </button>
        </div>
      </div>
      
      <!-- Contact Modal Overlay -->
      <ContactModal 
        :show="showContactTip" 
        :config="contactConfig" 
        @close="showContactTip = false" 
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, nextTick } from 'vue';
import { t, setLanguage } from './i18n';
import { useChat } from '@huida/common';
import ChatLauncher from './components/ChatLauncher.vue';
import ChatHeader from './components/ChatHeader.vue';
import ChatMessageList from './components/ChatMessageList.vue';
import ChatInput from './components/ChatInput.vue';
import ContactModal from './components/ContactModal.vue';

const props = defineProps<{
  contactUrl?: string;
  apiEndpoint?: string;
  title?: string;
  launcherIcon?: string;
  launcherStyle?: Record<string, string>;
  contactSupport?: {
    enabled?: boolean;
    type?: 'text' | 'img';
    content?: string;
    label?: string;
  };
}>();

const contactConfig = computed(() => {
  // Backward compatibility
  if (props.contactUrl && !props.contactSupport) {
    return {
      enabled: true,
      type: 'text' as const,
      content: props.contactUrl,
      label: t('contactHuman')
    };
  }

  // Default config
  const defaults = {
    enabled: true,
    type: 'text' as const,
    content: '#',
    label: t('contactHuman')
  };

  if (!props.contactSupport) {
    return defaults;
  }

  return { ...defaults, ...props.contactSupport } as {
    enabled: boolean;
    type: 'text' | 'img';
    content: string;
    label: string;
  };
});

const isOpen = ref(false);
const showContactTip = ref(false);
const inputMessage = ref('');
const messagesListRef = ref<InstanceType<typeof ChatMessageList> | null>(null);

const {
  messages,
  isLoading,
  isStreaming,
  isDeepThinkingEnabled,
  sendMessage,
  initSession,
  clearSession
} = useChat({
  apiEndpoint: props.apiEndpoint,
  initialMessage: t('greeting'),
  t: t as (k: string) => string,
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

onMounted(() => {
  setLanguage(navigator.language);
  initSession();
});
</script>

<style scoped>
.ai-chat-widget-container {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
  position: fixed;
  bottom: 20px;
  right: 20px;
  z-index: 9999;
}

.chat-window {
  width: 350px;
  height: 500px;
  background: white;
  border-radius: 12px;
  box-shadow: 0 5px 20px rgba(0, 0, 0, 0.2);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  animation: slideIn 0.3s ease-out;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateY(20px);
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
  color: #007bff;
  text-decoration: underline;
  cursor: pointer;
  font-size: 12px;
  padding: 0;
}

.contact-link-btn:hover {
  color: #0056b3;
}
</style>
