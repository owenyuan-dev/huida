<template>
  <div v-if="!isOpen" class="chat-bubble" @click="$emit('toggle')" :style="customStyle">
    <img v-if="safeIcon" :src="safeIcon" alt="Chat" class="launcher-icon" />
    <svg
      v-else
      xmlns="http://www.w3.org/2000/svg"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      stroke-linecap="round"
      stroke-linejoin="round"
    >
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
    </svg>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { safeImageUrl } from '../utils/sanitize';

const props = defineProps<{
  isOpen: boolean;
  icon?: string;
  customStyle?: Record<string, string>;
}>();

const safeIcon = computed(() => safeImageUrl(props.icon));

defineEmits(['toggle']);
</script>

<style scoped>
.chat-bubble {
  width: 60px;
  height: 60px;
  background-color: #007bff;
  color: white;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  transition: transform 0.2s;
  overflow: hidden;
}

.launcher-icon {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.chat-bubble:hover {
  transform: scale(1.1);
}
</style>
