<template>
  <div v-if="show" class="modal-overlay" @click.self="$emit('close')">
    <div class="modal-content" :class="{ 'modal-form': isForm }">
      <button class="modal-close-btn" type="button" :title="t('close')" @click="$emit('close')">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="18" y1="6" x2="6" y2="18"></line>
          <line x1="6" y1="6" x2="18" y2="18"></line>
        </svg>
      </button>

      <div v-if="status === 'success'" class="modal-body success-body">
        <h3>{{ t('contactSuccessTitle') }}</h3>
        <p>{{ t('contactSuccessBody') }}</p>
        <button class="primary-btn" type="button" @click="$emit('close')">{{ t('close') }}</button>
      </div>

      <div v-else-if="isForm" class="modal-body form-body">
        <h3>{{ config.title || t('contactFormTitle') }}</h3>
        <p class="form-hint">{{ config.hint || t('contactFormHint') }}</p>
        <form @submit.prevent="handleSubmit">
          <label>
            <span>{{ t('nameLabel') }}</span>
            <input v-model="name" type="text" maxlength="80" required autocomplete="name" />
          </label>
          <label>
            <span>{{ t('contactLabel') }}</span>
            <input v-model="contact" type="text" maxlength="120" required autocomplete="email" />
          </label>
          <label>
            <span>{{ t('messageLabel') }}</span>
            <textarea v-model="message" rows="4" maxlength="2000" required></textarea>
          </label>
          <input v-model="website" class="honeypot" type="text" tabindex="-1" autocomplete="off" aria-hidden="true" />
          <label class="consent-row">
            <input v-model="consent" type="checkbox" required />
            <span>{{ t('consentLabel') }}</span>
          </label>
          <p v-if="formError || errorMessage" class="form-error">{{ formError || errorMessage }}</p>
          <button class="primary-btn" type="submit" :disabled="status === 'submitting'">
            {{ status === 'submitting' ? t('submittingContact') : t('submitContact') }}
          </button>
        </form>
      </div>

      <div v-else class="modal-body">
        <span v-if="config.type === 'text'" class="modal-text">{{ config.content }}</span>
        <img v-else-if="config.type === 'img' && safeImgSrc" :src="safeImgSrc" class="modal-image" alt="Contact" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { t } from '../i18n';
import { safeImageUrl } from '../utils/sanitize';

const props = defineProps<{
  show: boolean;
  config: {
    type?: 'text' | 'img' | 'form';
    content?: string;
    label?: string;
    title?: string;
    hint?: string;
  };
  status?: 'idle' | 'submitting' | 'success' | 'error';
  errorMessage?: string;
}>();

const emit = defineEmits<{
  close: [];
  submit: [payload: { name: string; contact: string; message: string; consent: boolean; website: string }];
}>();

const isForm = computed(() => props.config.type === 'form');
const safeImgSrc = computed(() => safeImageUrl(props.config.content || ''));

const name = ref('');
const contact = ref('');
const message = ref('');
const consent = ref(true);
const website = ref('');
const formError = ref('');

watch(
  () => props.show,
  visible => {
    if (visible) {
      formError.value = '';
      website.value = '';
      if (props.status === 'idle') {
        name.value = '';
        contact.value = '';
        message.value = '';
      }
      if (props.status !== 'success') {
        consent.value = true;
      }
    }
  }
);

const handleSubmit = () => {
  formError.value = '';
  if (!name.value.trim() || !contact.value.trim() || message.value.trim().length < 5) {
    formError.value = props.errorMessage || t('contactError');
    return;
  }
  if (!consent.value) {
    formError.value = t('consentLabel');
    return;
  }
  emit('submit', {
    name: name.value.trim(),
    contact: contact.value.trim(),
    message: message.value.trim(),
    consent: consent.value,
    website: website.value
  });
};
</script>

<style scoped>
.modal-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.5);
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  animation: fadeIn 0.2s ease-out;
  border-radius: 12px;
}

.modal-content {
  background: white;
  padding: 20px;
  border-radius: 8px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
  position: relative;
  max-width: 80%;
  max-height: 85%;
  overflow: auto;
  animation: scaleIn 0.2s ease-out;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.modal-form {
  width: 86%;
  align-items: stretch;
}

.modal-close-btn {
  position: absolute;
  top: 8px;
  right: 8px;
  background: none;
  border: none;
  cursor: pointer;
  color: #666;
  padding: 4px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background-color 0.2s;
}

.modal-close-btn:hover {
  background-color: #f0f0f0;
  color: #333;
}

.modal-body {
  margin-top: 10px;
  display: flex;
  justify-content: center;
  align-items: center;
  width: 100%;
}

.form-body {
  display: block;
  color: #1f2937;
}

.form-body h3 {
  margin: 0 0 6px;
  font-size: 16px;
}

.form-hint {
  margin: 0 0 14px;
  font-size: 12px;
  color: #6b7280;
  line-height: 1.5;
}

.form-body form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.form-body label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: #374151;
}

.form-body input[type='text'],
.form-body textarea {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  padding: 8px 10px;
  font-size: 13px;
  font-family: inherit;
  color: #111827;
  background: #fff;
}

.form-body textarea {
  resize: vertical;
  min-height: 84px;
}

.consent-row {
  flex-direction: row !important;
  align-items: flex-start;
  gap: 8px !important;
  color: #4b5563 !important;
  line-height: 1.45;
}

.consent-row input {
  margin-top: 2px;
}

.honeypot {
  position: absolute;
  left: -9999px;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.form-error {
  margin: 0;
  color: #dc2626;
  font-size: 12px;
}

.primary-btn {
  background: var(--huida-accent, #2563eb);
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 9px 12px;
  font-size: 13px;
  cursor: pointer;
}

.primary-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.success-body {
  flex-direction: column;
  gap: 8px;
  text-align: center;
  color: #1f2937;
}

.success-body h3 {
  margin: 0;
  font-size: 16px;
}

.success-body p {
  margin: 0 0 8px;
  font-size: 13px;
  color: #4b5563;
}

.modal-text {
  font-size: 16px;
  color: #333;
  word-break: break-all;
  text-align: center;
}

.modal-image {
  max-width: 100%;
  max-height: 300px;
  object-fit: contain;
  border-radius: 4px;
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes scaleIn {
  from { transform: scale(0.9); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}
</style>
