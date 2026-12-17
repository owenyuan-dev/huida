'use client';

import Script from 'next/script';

const WIDGET_SRC =
  process.env.NEXT_PUBLIC_HUIDA_WIDGET_SRC || 'https://kb.owenyuan.dev/widget/huida-chat-widget.js';
const API_BASE = process.env.NEXT_PUBLIC_HUIDA_API_BASE || 'https://kb.owenyuan.dev/rag-api/api/v1';
const WIDGET_KEY = process.env.NEXT_PUBLIC_HUIDA_WIDGET_KEY || '';

declare global {
  interface Window {
    HuidaAiWidget?: {
      init: (options: Record<string, unknown>) => HTMLElement;
    };
  }
}

export function HuidaWidget() {
  if (!WIDGET_KEY) return null;

  return (
    <Script
      id="huida-widget"
      src={WIDGET_SRC}
      strategy="afterInteractive"
      onLoad={() => {
        if (document.getElementById('huida-widget-instance')) return;
        const widget = window.HuidaAiWidget?.init({
          apiEndpoint: API_BASE,
          widgetKey: WIDGET_KEY,
          title: 'AI 助手',
          theme: 'auto',
          language: 'auto',
          contactSupport: {
            enabled: true,
            type: 'form',
            label: '联系我们',
            title: '留下联系方式',
            hint: '我们会附上最近的对话记录，尽快回复您。'
          }
        });
        widget?.setAttribute('id', 'huida-widget-instance');
      }}
    />
  );
}

export default HuidaWidget;
