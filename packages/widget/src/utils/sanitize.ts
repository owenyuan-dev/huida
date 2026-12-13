import DOMPurify from 'dompurify';

const SAFE_IMAGE_URL_RE = /^(?:https?:\/\/|\/(?!\/)|data:image\/(?:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=]+$)/i;

let hookRegistered = false;

function ensureLinkHook(): void {
  if (hookRegistered || typeof window === 'undefined') return;
  hookRegistered = true;
  DOMPurify.addHook('afterSanitizeAttributes', node => {
    if (node.tagName === 'A') {
      node.setAttribute('target', '_blank');
      node.setAttribute('rel', 'noopener noreferrer');
    }
  });
}

export function sanitizeHtml(dirtyHtml: string): string {
  ensureLinkHook();
  return DOMPurify.sanitize(dirtyHtml, {
    USE_PROFILES: { html: true },
    FORBID_TAGS: ['script', 'style', 'iframe', 'object', 'embed', 'svg', 'math'],
    FORBID_ATTR: ['onerror', 'onload', 'onclick', 'onmouseover', 'style'],
    ALLOWED_URI_REGEXP: /^(?:(?:https?|mailto):|[^a-z]|[a-z+.-]+(?:[^a-z+.-:]|$))/i
  });
}

export function safeImageUrl(raw?: string): string {
  if (!raw) return '';
  const trimmed = raw.trim();
  return SAFE_IMAGE_URL_RE.test(trimmed) ? trimmed : '';
}
