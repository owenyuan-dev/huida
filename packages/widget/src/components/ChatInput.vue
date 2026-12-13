<template>
  <div class="chat-input-container">
    <div class="chat-options">
      <label class="deep-thinking-toggle">
        <div class="switch">
          <input type="checkbox" :checked="isDeepThinking" @change="$emit('update:isDeepThinking', ($event.target as HTMLInputElement).checked)" />
          <span class="slider"></span>
        </div>
        <span class="label-text">{{ deepThinkingText }}</span>
      </label>
    </div>
    <div class="chat-input">
      <input 
        :value="modelValue" 
        @input="$emit('update:modelValue', ($event.target as HTMLInputElement).value)"
        :placeholder="placeholder" 
        @keyup.enter="$emit('send')" 
      />
      <button v-if="isLoading" type="button" class="stop-btn" @click="$emit('stop')">
        停止
      </button>
      <button v-else type="button" :disabled="!modelValue.trim()" @click="$emit('send')">
        {{ sendText }}
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  modelValue: string;
  isLoading: boolean;
  isDeepThinking: boolean;
  placeholder?: string;
  sendText?: string;
  deepThinkingText?: string;
}>();

defineEmits(['update:modelValue', 'update:isDeepThinking', 'send', 'stop']);
</script>

<style scoped>
.chat-input-container {
  border-top: 1px solid var(--huida-border, #e5e7eb);
  background: var(--huida-card-bg, #ffffff);
}

.chat-options {
  padding: 8px 15px 0;
  display: flex;
  align-items: center;
}

.deep-thinking-toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: #666;
  cursor: pointer;
  user-select: none;
}

.switch {
  position: relative;
  display: inline-block;
  width: 36px;
  height: 20px;
}

.switch input {
  opacity: 0;
  width: 0;
  height: 0;
}

.slider {
  position: absolute;
  cursor: pointer;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background-color: #ccc;
  transition: .4s;
  border-radius: 34px;
}

.slider:before {
  position: absolute;
  content: "";
  height: 16px;
  width: 16px;
  left: 2px;
  bottom: 2px;
  background-color: white;
  transition: .4s;
  border-radius: 50%;
}

input:checked + .slider {
  background-color: #007bff;
}

input:checked + .slider:before {
  transform: translateX(16px);
}

.chat-input {
  display: flex;
  padding: 10px;
}

.chat-input input {
  flex: 1;
  padding: 8px 12px;
  border: 1px solid var(--huida-border, #d1d5db);
  background: var(--huida-card-bg, #ffffff);
  color: var(--huida-text, #1f2937);
  border-radius: 20px;
  outline: none;
  font-size: 14px;
}

.chat-input button.stop-btn {
  background: #dc2626;
}

.chat-input button.stop-btn:hover {
  background: #b91c1c;
}

.chat-input input:focus {
  border-color: #007bff;
}

.chat-input button {
  margin-left: 8px;
  padding: 8px 16px;
  background: #007bff;
  color: white;
  border: none;
  border-radius: 20px;
  cursor: pointer;
  font-weight: 500;
  transition: background 0.2s;
}

.chat-input button:disabled {
  background: #ccc;
  cursor: not-allowed;
}

.chat-input button:not(:disabled):hover {
  background: #0056b3;
}
</style>
