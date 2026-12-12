/*
 * @Date: 2025-12-18 11:58:42
 * @LastEditors: yosan
 * @LastEditTime: 2025-12-22 17:21:43
 * @FilePath: /huida-service/packages/frontend-widget/src/i18n.ts
 */
import { reactive } from 'vue';

const messages = {
  en: {
    placeholder: 'Type your message...',
    send: 'Send',
    contactHuman: 'Contact Human',
    greeting: 'Hello! How can I help you today?',
    thinking: 'Thinking...',
    error: 'Something went wrong. Please try again.',
    sources: 'Sources',
    deepThinking: 'Deep Thinking',
    newSession: 'New Session',
    confirmClearSession: 'Are you sure you want to start a new session? This will clear your current chat history.'
  },
  zh: {
    placeholder: '请输入您的消息...',
    send: '发送',
    contactHuman: '联系人工',
    greeting: '您好！请问有什么可以帮您？',
    thinking: '思考中...',
    error: '出错了，请重试。',
    sources: '参考来源',
    deepThinking: '深度思考',
    newSession: '新会话',
    confirmClearSession: '确定要开始新会话吗？这将清空当前的聊天记录。'
  }
};

export const currentLang = reactive({ value: 'en' });

export function t(key: keyof (typeof messages)['en']) {
  const lang = currentLang.value as 'en' | 'zh';
  return messages[lang][key] || messages['en'][key];
}

export function setLanguage(lang: string) {
  if (lang.startsWith('zh')) {
    currentLang.value = 'zh';
  } else {
    currentLang.value = 'en';
  }
}
