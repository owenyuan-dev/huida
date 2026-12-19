import { defineCustomElement } from 'vue';
import markdownCss from 'github-markdown-css/github-markdown.css?inline';
import hljsCss from 'highlight.js/styles/github.css?inline';
import App from './App.vue';

// 将第三方 Markdown / 代码高亮样式显式注入 ShadowRoot，实现单文件自包含且零污染宿主页面
const appStyles = Array.isArray((App as { styles?: string[] }).styles)
  ? ((App as { styles?: string[] }).styles as string[])
  : [];

export const AiChatWidget = defineCustomElement(App, {
  styles: [...appStyles, markdownCss, hljsCss]
});

export interface HuidaWidgetInitOptions {
  tagName?: string;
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
}

export function init(options: HuidaWidgetInitOptions = {}): HTMLElement {
  const tagName = options.tagName || 'huida-chat-widget';

  if (!customElements.get(tagName)) {
    customElements.define(tagName, AiChatWidget);
  }

  const widget = document.createElement(tagName) as HTMLElement & Record<string, unknown>;
  if (options.contactUrl) widget.setAttribute('contact-url', options.contactUrl);
  if (options.apiEndpoint) widget.setAttribute('api-endpoint', options.apiEndpoint);
  if (options.title) widget.setAttribute('title', options.title);
  if (options.theme) widget.setAttribute('theme', options.theme);
  if (options.language) widget.setAttribute('language', options.language);
  if (options.launcherIcon) widget.setAttribute('launcher-icon', options.launcherIcon);

  // 安全约束：敏感凭证仅通过内存 JS 属性传递，严禁写入明文 DOM Attribute
  if (options.widgetKey) widget.widgetKey = options.widgetKey;
  if (options.bearerToken) widget.bearerToken = options.bearerToken;
  if (options.kbIds) widget.kbIds = options.kbIds;
  if (options.launcherStyle) widget.launcherStyle = options.launcherStyle;
  if (options.contactSupport) widget.contactSupport = options.contactSupport;

  document.body.appendChild(widget);
  return widget;
}

declare global {
  interface Window {
    HuidaAiWidget: {
      init: typeof init;
      AiChatWidget: typeof AiChatWidget;
    };
  }
}

if (typeof window !== 'undefined') {
  window.HuidaAiWidget = { init, AiChatWidget };
}
