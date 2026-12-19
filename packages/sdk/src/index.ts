/**
 * @huida/sdk
 * 零依赖跨端核心 SDK：通过可插拔 RequestAdapter 同时适配浏览器、管理后台、微信小程序、uni-app 与原生 App。
 */

export type RetrievalMode = 'dense' | 'bm25' | 'hybrid';

export interface Citation {
  ref_index: number;
  chunk_id: number;
  doc_id: number;
  filename: string;
  source_url?: string;
  page_no: number;
  heading_path: string;
  snippet: string;
  parent_content?: string;
  rerank_score?: number | null;
}

export interface WidgetConfig {
  title: string;
  welcome: string;
  default_kb_ids: number[];
  public_kb_ids?: number[];
  suggested_questions: string[];
  supports_sse: boolean;
  supports_sync_fallback: boolean;
  auth_required: boolean;
  supports_contact_form?: boolean;
}

export interface ChatOptions {
  question: string;
  language?: 'zh' | 'en' | 'auto';
  kb_ids?: number[] | null;
  retrieval_mode?: RetrievalMode;
  use_rerank?: boolean;
  use_parent_context?: boolean;
  refusal_threshold?: number;
  max_per_doc?: number;
  use_query_rewrite?: boolean;
  use_semantic_cache?: boolean;
  user_id?: string;
}

export type FeedbackRating = -1 | 0 | 1;

export interface ChatSyncResponse {
  log_id: number;
  question: string;
  answer: string;
  is_refused: boolean;
  refusal_reason?: string;
  top_score?: number | null;
  citations: Citation[];
  timings_ms: Record<string, number>;
  model: string;
}

export interface StreamHandlers {
  onStatus?: (stage: string, message: string) => void;
  onCitations?: (citations: Citation[], meta: { is_refused: boolean; top_score?: number | null }) => void;
  onDelta?: (delta: string) => void;
  onDone?: (meta: { log_id: number; is_refused: boolean; timings_ms: Record<string, number>; model: string }) => void;
  onError?: (err: Error) => void;
}

/** 适配小程序 wx.request / uni.request / axios / fetch 的统一同步请求接口 */
export type JsonRequestAdapter = <T = unknown>(req: {
  url: string;
  method: 'GET' | 'POST';
  headers: Record<string, string>;
  body?: unknown;
}) => Promise<T>;

export interface HuidaClientConfig {
  /** API 根路径，例如 '/rag-api/api/v1' 或 'https://rag.example.com/api/gateway' */
  apiBase: string;
  /** 官网/小程序公开客服轻量密钥（可选） */
  widgetKey?: string;
  /** 管理后台/企业内网 Phase 2 Spring Boot JWT 令牌（可选） */
  bearerToken?: string;
  /** 默认绑定的知识库 ID 列表 */
  defaultKbIds?: number[];
  /** 自定义请求适配器（小程序 / uni-app 必传） */
  requestAdapter?: JsonRequestAdapter;
}

const defaultFetchAdapter: JsonRequestAdapter = async ({ url, method, headers, body }) => {
  const resp = await fetch(url, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status} ${resp.statusText}`;
    try {
      const errBody = await resp.json();
      if (errBody?.detail) detail = String(errBody.detail);
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  return resp.json();
};

export class HuidaClient {
  private apiBase: string;
  private widgetKey?: string;
  private bearerToken?: string;
  private defaultKbIds?: number[];
  private adapter: JsonRequestAdapter;

  constructor(config: HuidaClientConfig) {
    this.apiBase = config.apiBase.replace(/\/+$/, '');
    this.widgetKey = config.widgetKey;
    this.bearerToken = config.bearerToken;
    this.defaultKbIds = config.defaultKbIds;
    this.adapter = config.requestAdapter ?? defaultFetchAdapter;
  }

  public setAuth(auth: { bearerToken?: string; widgetKey?: string; defaultKbIds?: number[] }) {
    if (auth.bearerToken !== undefined) this.bearerToken = auth.bearerToken;
    if (auth.widgetKey !== undefined) this.widgetKey = auth.widgetKey;
    if (auth.defaultKbIds !== undefined) this.defaultKbIds = auth.defaultKbIds;
  }

  private buildHeaders(): Record<string, string> {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (this.widgetKey) headers['X-Widget-Key'] = this.widgetKey;
    if (this.bearerToken) headers['Authorization'] = `Bearer ${this.bearerToken}`;
    return headers;
  }

  public fetchConfig(): Promise<WidgetConfig> {
    return this.adapter<WidgetConfig>({
      url: `${this.apiBase}/widget/config`,
      method: 'GET',
      headers: this.buildHeaders(),
    });
  }

  public submitFeedback(
    logId: number,
    rating: FeedbackRating,
    note = ''
  ): Promise<{ updated: boolean; log_id: number; rating: number }> {
    return this.adapter<{ updated: boolean; log_id: number; rating: number }>({
      url: `${this.apiBase}/logs/${logId}/feedback`,
      method: 'POST',
      headers: this.buildHeaders(),
      body: { rating, note },
    });
  }

  public chatSync(options: ChatOptions): Promise<ChatSyncResponse> {
    const payload = {
      retrieval_mode: 'hybrid',
      use_rerank: true,
      use_parent_context: true,
      use_query_rewrite: true,
      use_semantic_cache: true,
      kb_ids: options.kb_ids ?? this.defaultKbIds ?? null,
      ...options,
    };
    return this.adapter<ChatSyncResponse>({
      url: `${this.apiBase}/chat`,
      method: 'POST',
      headers: this.buildHeaders(),
      body: payload,
    });
  }

  public async chatStream(
    options: ChatOptions,
    handlers: StreamHandlers,
    signal?: AbortSignal
  ): Promise<void> {
    const payload = {
      retrieval_mode: 'hybrid',
      use_rerank: true,
      use_parent_context: true,
      use_query_rewrite: true,
      use_semantic_cache: true,
      kb_ids: options.kb_ids ?? this.defaultKbIds ?? null,
      ...options,
    };
    const resp = await fetch(`${this.apiBase}/chat/stream`, {
      method: 'POST',
      headers: this.buildHeaders(),
      body: JSON.stringify(payload),
      signal,
    });
    if (!resp.ok || !resp.body) {
      let detail = `HTTP ${resp.status}`;
      try {
        const errBody = await resp.json();
        if (errBody?.detail) detail = String(errBody.detail);
      } catch {
        // ignore
      }
      throw new Error(`SSE 请求失败: ${detail}`);
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let streamError: Error | null = null;

    const emitBlock = (block: string) => {
      let eventName = 'message';
      const dataLines: string[] = [];
      for (const line of block.split(/\r?\n/)) {
        if (line.startsWith('event:')) eventName = line.slice(6).trim();
        else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
      }
      if (!dataLines.length) return;
      try {
        const data = JSON.parse(dataLines.join('\n'));
        if (eventName === 'status') handlers.onStatus?.(data.stage, data.message);
        else if (eventName === 'citations') handlers.onCitations?.(data.citations || [], data);
        else if (eventName === 'delta') handlers.onDelta?.(data.content || '');
        else if (eventName === 'done') handlers.onDone?.(data);
        else if (eventName === 'error') {
          streamError = new Error(data?.message || '流式生成失败');
          handlers.onError?.(streamError);
        }
      } catch {
        // ignore malformed sse chunk
      }
    };

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const blocks = buffer.split(/\r?\n\r?\n/);
        buffer = blocks.pop() ?? '';
        for (const b of blocks) {
          if (b.trim()) emitBlock(b);
        }
      }
      buffer += decoder.decode();
      if (buffer.trim()) emitBlock(buffer);
    } finally {
      reader.releaseLock();
    }
    if (streamError) throw streamError;
  }
}
