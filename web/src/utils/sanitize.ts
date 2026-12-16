import DOMPurify from 'dompurify';

let hookRegistered = false;

function ensureLinkHook(): void {
  if (hookRegistered || typeof window === 'undefined') return;
  hookRegistered = true;
  DOMPurify.addHook('afterSanitizeAttributes', (node) => {
    if (node.tagName === 'A') {
      node.setAttribute('target', '_blank');
      node.setAttribute('rel', 'noopener noreferrer');
    }
  });
}

/** 统一净化 Markdown 渲染结果，阻断 script/iframe/事件属性与危险 URL。 */
export function sanitizeHtml(dirtyHtml: string): string {
  ensureLinkHook();
  return DOMPurify.sanitize(dirtyHtml, {
    USE_PROFILES: { html: true },
    FORBID_TAGS: ['script', 'style', 'iframe', 'object', 'embed', 'svg', 'math'],
    FORBID_ATTR: ['onerror', 'onload', 'onclick', 'onmouseover', 'style'],
    ALLOWED_URI_REGEXP: /^(?:(?:https?|mailto):|[^a-z]|[a-z+.-]+(?:[^a-z+.-:]|$))/i,
  });
}
