<!--
 * @Date: 2025-12-22 13:30:15
 * @LastEditors: yosan
 * @LastEditTime: 2025-12-22 17:28:04
 * @FilePath: /huida-service/packages/frontend-widget/src/components/ThinkingBlock.vue
-->
<template>
  <div class="thinking-block">
    <div class="thinking-header" @click="toggle">
      <span class="icon">💭</span>
      <span class="title">{{ displayTitle }}</span>
      <span class="arrow" :class="{ expanded: isExpanded }">▼</span>
    </div>
    <div v-if="isExpanded" class="thinking-content markdown-body" v-html="renderedContent"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue';
import MarkdownIt from 'markdown-it';
import { sanitizeHtml } from '../utils/sanitize';

const props = defineProps<{
  content: string;
  duration?: number;
}>();

const isExpanded = ref(false);

const toggle = () => {
  isExpanded.value = !isExpanded.value;
};

const displayTitle = computed(() => {
  if (props.duration) {
    return `已完成深度思考 用时${props.duration}秒`;
  }
  return '正在深度思考中...';
});

const md = new MarkdownIt({
  html: false,
  linkify: true,
  typographer: true
});

const renderedContent = computed(() => sanitizeHtml(md.render(props.content)));
</script>

<style scoped>
.thinking-block {
  border: 1px solid #e0e0e0;
  border-radius: 8px;
  background-color: #f9f9f9;
  margin-bottom: 10px;
  overflow: hidden;
}

.thinking-header {
  padding: 8px 12px;
  background-color: #f0f0f0;
  cursor: pointer;
  display: flex;
  align-items: center;
  font-size: 13px;
  color: #555;
  user-select: none;
}

.thinking-header:hover {
  background-color: #e8e8e8;
}

.icon {
  margin-right: 6px;
}

.title {
  flex: 1;
  font-weight: 600;
}

.arrow {
  font-size: 10px;
  transition: transform 0.2s;
}

.arrow.expanded {
  transform: rotate(180deg);
}

.thinking-content {
  padding: 10px 12px;
  font-size: 13px;
  color: #666;
  border-top: 1px solid #e0e0e0;
}
</style>
