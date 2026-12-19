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
    confirmClearSession: 'Are you sure you want to start a new session? This will clear your current chat history.',
    contactFormTitle: 'Leave a message',
    contactFormHint: 'Tell us how to reach you. The recent chat will be attached to help us reply faster.',
    nameLabel: 'Your name',
    contactLabel: 'Email / WeChat / Phone',
    messageLabel: 'What can we help with?',
    consentLabel: 'I agree that this message and recent chat may be stored to handle my request.',
    submitContact: 'Submit',
    submittingContact: 'Submitting...',
    contactSuccessTitle: 'Message received',
    contactSuccessBody: 'Thanks! We will get back to you soon.',
    contactError: 'Submission failed. Please try again later.',
    close: 'Close'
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
    confirmClearSession: '确定要开始新会话吗？这将清空当前的聊天记录。',
    contactFormTitle: '留下联系方式',
    contactFormHint: '请留下联系方式，我们会附上最近对话，尽快回复您。',
    nameLabel: '您的称呼',
    contactLabel: '邮箱 / 微信 / 手机号',
    messageLabel: '需要咨询的问题',
    consentLabel: '我同意保存本次留言与最近对话，用于处理我的咨询。',
    submitContact: '提交',
    submittingContact: '提交中...',
    contactSuccessTitle: '已收到您的留言',
    contactSuccessBody: '感谢联系，我们会尽快回复您。',
    contactError: '提交失败，请稍后重试。',
    close: '关闭'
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
