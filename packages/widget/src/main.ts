import { defineCustomElement } from 'vue';
import App from './App.vue';

// App.styles will be an array of CSS strings if compiled in custom element mode
// But we need to check if Vite/Vue plugin is configured correctly.
// If 'customElement: true' is in vite config, this should work.

export const AiChatWidget = defineCustomElement(App);

export function init(options: {
  tagName?: string;
  contactUrl?: string;
  apiEndpoint?: string;
  title?: string;
  launcherIcon?: string;
  launcherStyle?: Record<string, string>;
  contactSupport?: {
    enabled?: boolean;
    type?: 'link' | 'text';
    content?: string;
    label?: string;
  };
} = {}) {
  const tagName = options.tagName || 'ai-chat-widget';

  if (!customElements.get(tagName)) {
    customElements.define(tagName, AiChatWidget);
  }

  // Create instance and append to body
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const widget = document.createElement(tagName) as any;
  if (options.contactUrl) {
    widget.setAttribute('contact-url', options.contactUrl);
  }
  if (options.apiEndpoint) {
    widget.setAttribute('api-endpoint', options.apiEndpoint);
  }
  if (options.title) {
    widget.setAttribute('title', options.title);
  }
  if (options.launcherIcon) {
    widget.setAttribute('launcher-icon', options.launcherIcon);
  }
  
  // Pass complex objects as properties
  if (options.launcherStyle) {
    widget.launcherStyle = options.launcherStyle;
  }
  if (options.contactSupport) {
    widget.contactSupport = options.contactSupport;
  }

  document.body.appendChild(widget);
}

// Expose to window for UMD/IIFE usage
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
