<template>
  <div ref="messagesContainer" class="chat-messages">
    <div v-for="(msg, index) in messages" :key="msg.id" :class="['message', msg.role]">
      <!-- Render Markdown for assistant, plain text for user -->
      <div v-if="msg.role === 'assistant'" class="message-content markdown-body">
        <ThinkingBlock v-if="msg.thinking" :content="msg.thinking" :duration="msg.thinkingDuration" />
        <div v-html="renderMarkdown(msg.content)"></div>
        <div v-if="isStreaming && index === messages.length - 1" class="streaming-indicator">
          <svg width="24" height="12" viewBox="0 0 40 20" xmlns="http://www.w3.org/2000/svg">
            <circle cx="6" cy="10" r="4" fill="#888">
              <animate attributeName="opacity" dur="1s" values="0.3;1;0.3" repeatCount="indefinite" begin="0s" />
            </circle>
            <circle cx="20" cy="10" r="4" fill="#888">
              <animate attributeName="opacity" dur="1s" values="0.3;1;0.3" repeatCount="indefinite" begin="0.2s" />
            </circle>
            <circle cx="34" cy="10" r="4" fill="#888">
              <animate attributeName="opacity" dur="1s" values="0.3;1;0.3" repeatCount="indefinite" begin="0.4s" />
            </circle>
          </svg>
        </div>
      </div>
      <div v-else class="message-content">{{ msg.content }}</div>

      <!-- Show sources if available -->
      <div v-if="msg.sources && msg.sources.length > 0" class="sources">
        <div class="sources-title">{{ sourcesTitle }}:</div>
        <ul>
          <li v-for="(source, idx) in msg.sources" :key="idx">
            <a
              v-if="source.url"
              :href="source.url"
              target="_blank"
              rel="noopener noreferrer"
            >{{ source.filename }}</a>
            <span v-else>{{ source.filename }}</span>
            ({{ Math.round(source.similarity * 100) }}%)
          </li>
        </ul>
      </div>
    </div>

    <!-- Loading Indicator -->
    <div v-if="isLoading && !isStreaming" class="message assistant">
      <div class="message-content loading">
        <svg width="40" height="20" viewBox="0 0 40 20" xmlns="http://www.w3.org/2000/svg">
          <circle cx="6" cy="10" r="4" fill="#888">
            <animate attributeName="opacity" dur="1s" values="0.3;1;0.3" repeatCount="indefinite" begin="0s" />
          </circle>
          <circle cx="20" cy="10" r="4" fill="#888">
            <animate attributeName="opacity" dur="1s" values="0.3;1;0.3" repeatCount="indefinite" begin="0.2s" />
          </circle>
          <circle cx="34" cy="10" r="4" fill="#888">
            <animate attributeName="opacity" dur="1s" values="0.3;1;0.3" repeatCount="indefinite" begin="0.4s" />
          </circle>
        </svg>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, nextTick, watch, onMounted } from 'vue';
import ThinkingBlock from './ThinkingBlock.vue';
import MarkdownIt from 'markdown-it';
import hljs from 'highlight.js/lib/core';
import javascript from 'highlight.js/lib/languages/javascript';
import typescript from 'highlight.js/lib/languages/typescript';
import python from 'highlight.js/lib/languages/python';
import bash from 'highlight.js/lib/languages/bash';
import json from 'highlight.js/lib/languages/json';
import xml from 'highlight.js/lib/languages/xml';
import css from 'highlight.js/lib/languages/css';
import sql from 'highlight.js/lib/languages/sql';
import java from 'highlight.js/lib/languages/java';
import cpp from 'highlight.js/lib/languages/cpp';
import go from 'highlight.js/lib/languages/go';
import markdown from 'highlight.js/lib/languages/markdown';
import yaml from 'highlight.js/lib/languages/yaml';

import type { WidgetMessage } from '../composables/useHuidaChat';
import { sanitizeHtml } from '../utils/sanitize';

// Register common languages
hljs.registerLanguage('javascript', javascript);
hljs.registerLanguage('typescript', typescript);
hljs.registerLanguage('python', python);
hljs.registerLanguage('bash', bash);
hljs.registerLanguage('json', json);
hljs.registerLanguage('xml', xml);
hljs.registerLanguage('html', xml);
hljs.registerLanguage('css', css);
hljs.registerLanguage('sql', sql);
hljs.registerLanguage('java', java);
hljs.registerLanguage('cpp', cpp);
hljs.registerLanguage('go', go);
hljs.registerLanguage('markdown', markdown);
hljs.registerLanguage('yaml', yaml);

const props = defineProps<{
  messages: WidgetMessage[];
  isLoading: boolean;
  isStreaming: boolean;
  sourcesTitle?: string;
}>();

const messagesContainer = ref<HTMLElement | null>(null);

const md = new MarkdownIt({
  html: false,
  linkify: true,
  typographer: true
});

md.set({
  highlight: function (str, lang) {
    if (lang && hljs.getLanguage(lang)) {
      try {
        return (
          '<pre class="hljs"><code>' +
          hljs.highlight(str, { language: lang, ignoreIllegals: true }).value +
          '</code></pre>'
        );
      } catch (e) {
        console.warn('Highlight error:', e);
      }
    }
    return '<pre class="hljs"><code>' + md.utils.escapeHtml(str) + '</code></pre>';
  }
});

const renderMarkdown = (content: string) => {
  return sanitizeHtml(md.render(content));
};

const scrollToBottom = () => {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight;
    }
  });
};

// Expose scrollToBottom to parent
defineExpose({ scrollToBottom });

// Auto scroll on new messages
watch(() => props.messages.length, scrollToBottom);
// Also scroll when last message content changes (streaming)
watch(() => props.messages[props.messages.length - 1]?.content, scrollToBottom);

onMounted(() => {
  scrollToBottom();
});
</script>

<style scoped>
.chat-messages {
  flex: 1;
  padding: 15px;
  overflow-y: auto;
  background: var(--huida-surface, #f8f9fa);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.message {
  max-width: 80%;
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.4;
  word-wrap: break-word;
}

.message.user {
  align-self: flex-end;
  background: var(--huida-accent, #2563eb);
  color: white;
  border-bottom-right-radius: 2px;
}

.message.assistant {
  align-self: flex-start;
  background: var(--huida-card-bg, #ffffff);
  color: var(--huida-text, #1f2937);
  border: 1px solid var(--huida-border, #e5e7eb);
  border-bottom-left-radius: 2px;
}

/* Markdown Styles */
.markdown-body {
  font-size: 14px;
}
.markdown-body :deep(p) {
  margin-bottom: 8px;
}
.markdown-body :deep(p:last-child) {
  margin-bottom: 0;
}
.markdown-body :deep(pre) {
  background: #f6f8fa;
  padding: 10px;
  border-radius: 6px;
  overflow-x: auto;
}
.markdown-body :deep(code) {
  font-family:
    ui-monospace,
    SFMono-Regular,
    SF Mono,
    Menlo,
    Consolas,
    Liberation Mono,
    monospace;
  font-size: 12px;
}

.sources {
  margin-top: 8px;
  font-size: 11px;
  color: #666;
  border-top: 1px solid #eee;
  padding-top: 5px;
}

.sources-title {
  font-weight: bold;
  margin-bottom: 4px;
}

.sources ul {
  list-style: none;
  padding: 0;
  margin: 0;
}

.sources li {
  margin-bottom: 2px;
}

.sources a {
  color: var(--huida-accent, #2563eb);
  text-decoration: underline;
}

.loading {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 8px 12px;
}
</style>
