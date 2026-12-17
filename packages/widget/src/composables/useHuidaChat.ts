import { onBeforeUnmount, reactive, ref } from 'vue';
import { HuidaClient, type Citation } from '@huida/sdk';
import { currentLang } from '../i18n';

export interface WidgetSource {
  filename: string;
  pageNo?: number;
  similarity: number;
  url?: string;
}

export interface WidgetMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  thinking?: string;
  thinkingDuration?: number;
  sources?: WidgetSource[];
}

export interface UseHuidaChatOptions {
  getApiEndpoint: () => string | undefined;
  getWidgetKey: () => string | undefined;
  getBearerToken: () => string | undefined;
  getKbIds: () => number[] | undefined;
  getInitialMessage: () => string;
  onScrollToBottom?: () => void;
}

function normalizeApiBase(raw?: string): string {
  const cleaned = (raw || '/rag-api/api/v1').trim().replace(/\/+$/, '');
  return cleaned || '/rag-api/api/v1';
}

function headingAnchor(headingPath: string): string {
  const last = (headingPath || '').split('>').pop()?.trim() || '';
  return last
    .toLowerCase()
    .replace(/[`*_~[\](){}:：，。！？、；;,.!?'"“”‘’/\\|<>]/g, '')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '');
}

function citationUrl(citation: Citation): string | undefined {
  if (!citation.source_url) return undefined;
  if (citation.source_url.includes('#')) return citation.source_url;
  const anchor = headingAnchor(citation.heading_path || '');
  return anchor ? `${citation.source_url}#${anchor}` : citation.source_url;
}

export function useHuidaChat(options: UseHuidaChatOptions) {
  const messages = ref<WidgetMessage[]>([]);
  const isLoading = ref(false);
  const isStreaming = ref(false);
  const isDeepThinkingEnabled = ref(false);

  let abortController: AbortController | null = null;

  const createClient = () =>
    new HuidaClient({
      apiBase: normalizeApiBase(options.getApiEndpoint()),
      widgetKey: options.getWidgetKey(),
      bearerToken: options.getBearerToken(),
      defaultKbIds: options.getKbIds()
    });

  const abortActive = () => {
    if (abortController) {
      abortController.abort();
      abortController = null;
    }
    isLoading.value = false;
    isStreaming.value = false;
  };

  const initSession = () => {
    abortActive();
    messages.value = [
      reactive<WidgetMessage>({
        id: `init-${Date.now()}`,
        role: 'assistant',
        content: options.getInitialMessage()
      })
    ];
    options.onScrollToBottom?.();
  };

  const clearSession = () => {
    initSession();
  };

  const sendMessage = async (rawQuestion: string) => {
    const question = rawQuestion.trim();
    if (!question || isLoading.value) return;

    messages.value.push(
      reactive<WidgetMessage>({
        id: `u-${Date.now()}`,
        role: 'user',
        content: question
      })
    );

    // 必须使用 reactive() 包裹，确保流式回调变更触发 Vue 3 实时视图更新
    const assistantMsg = reactive<WidgetMessage>({
      id: `a-${Date.now() + 1}`,
      role: 'assistant',
      content: '',
      thinking: '',
      sources: []
    });
    messages.value.push(assistantMsg);
    options.onScrollToBottom?.();

    isLoading.value = true;
    isStreaming.value = false;
    const controller = new AbortController();
    abortController = controller;
    const startTs = performance.now();
    const client = createClient();

    try {
      await client.chatStream(
        {
          question,
          language: currentLang.value === 'zh' ? 'zh' : 'en',
          kb_ids: options.getKbIds() ?? null,
          use_query_rewrite: isDeepThinkingEnabled.value,
          use_semantic_cache: true,
          use_rerank: true,
          use_parent_context: true
        },
        {
          onStatus: (_stage, msg) => {
            if (isDeepThinkingEnabled.value && msg) {
              assistantMsg.thinking = assistantMsg.thinking ? `${assistantMsg.thinking}\n${msg}` : msg;
            }
          },
          onCitations: (citations: Citation[]) => {
            assistantMsg.sources = citations.map(c => ({
              filename: `${c.filename} (P.${c.page_no})`,
              pageNo: c.page_no,
              similarity: typeof c.rerank_score === 'number' ? Math.max(0, Math.min(1, c.rerank_score)) : 0.85,
              url: citationUrl(c)
            }));
          },
          onDelta: delta => {
            if (!isStreaming.value) {
              isStreaming.value = true;
              if (assistantMsg.thinking) {
                assistantMsg.thinkingDuration = Math.max(1, Math.round((performance.now() - startTs) / 1000));
              }
            }
            assistantMsg.content += delta;
            options.onScrollToBottom?.();
          },
          onError: err => {
            assistantMsg.content = assistantMsg.content || `请求失败：${err.message}`;
          }
        },
        controller.signal
      );
    } catch (err: unknown) {
      if (!(err instanceof DOMException && err.name === 'AbortError')) {
        const msg = err instanceof Error ? err.message : '服务暂不可用，请稍后重试';
        assistantMsg.content = assistantMsg.content || `请求失败：${msg}`;
      }
    } finally {
      if (abortController === controller) {
        isLoading.value = false;
        isStreaming.value = false;
        abortController = null;
      }
      options.onScrollToBottom?.();
    }
  };

  onBeforeUnmount(() => {
    abortActive();
  });

  const submitContact = async (payload: {
    name: string;
    contact: string;
    message: string;
    consent: boolean;
    website?: string;
  }) => {
    const base = normalizeApiBase(options.getApiEndpoint());
    const transcript = messages.value
      .filter(item => item.content.trim())
      .slice(-10)
      .map(item => ({ role: item.role, content: item.content.slice(0, 2000) }));
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    const widgetKey = options.getWidgetKey();
    if (widgetKey) headers['X-Widget-Key'] = widgetKey;
    const response = await fetch(`${base}/contact`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        ...payload,
        website: payload.website || '',
        transcript,
        page_url: typeof window !== 'undefined' ? window.location.href : '',
        language: currentLang.value,
        source: 'widget'
      })
    });
    if (!response.ok) {
      throw new Error(`contact_${response.status}`);
    }
    return response.json();
  };

  return {
    messages,
    isLoading,
    isStreaming,
    isDeepThinkingEnabled,
    sendMessage,
    initSession,
    clearSession,
    abortActive,
    submitContact
  };
}
