/**
 * huida 后端 API 与 SSE 流式客户端
 * 开发期通过 Vite 代理 /rag-api -> http://127.0.0.1:8000
 * 生产期通过 Nginx 反向代理 /rag-api -> backend:8000（或 Phase 2 Spring Boot 网关）
 */

const RAG_BASE = '/rag-api/api/v1';
const GATEWAY_BASE = '/gateway-api/api/gateway';

export type RetrievalMode = 'dense' | 'bm25' | 'hybrid';
export type ParseEngine = 'pymupdf' | 'vision_ocr' | 'smart_auto';
export type ChunkStrategy = 'recursive' | 'parent_child' | 'contextual';

export interface ProviderInfo {
  resolved: string;
  model: string;
  dimensions?: number;
}

export interface HealthResponse {
  status: string;
  bm25_backend: string;
  providers: {
    llm: ProviderInfo;
    embedding: ProviderInfo;
    rerank: ProviderInfo;
    ocr: ProviderInfo;
  };
}

export interface KnowledgeBaseItem {
  id: number;
  name: string;
  description: string;
  department_code: string;
  created_at: string;
  doc_count: number;
  chunk_count: number;
}

export interface DocumentItem {
  id: number;
  kb_id: number;
  filename: string;
  file_hash: string;
  page_count: number;
  processed_pages: number;
  ocr_pages: number;
  parse_engine: ParseEngine;
  chunk_strategy: ChunkStrategy;
  security_level?: 1 | 2 | 3;
  status: string;
  error_message: string;
  created_at: string;
  chunk_count: number;
}

export interface DocumentChunkItem {
  id: number;
  parent_id: number;
  chunk_index: number;
  page_no: number;
  heading_path: string;
  content: string;
  contextual_prefix: string;
  parent_content: string;
}

export interface DocumentChunksResponse {
  document: DocumentItem & { parsed_markdown: string };
  chunks: DocumentChunkItem[];
}

export interface CitationItem {
  ref_index: number;
  chunk_id: number;
  parent_id: number;
  doc_id: number;
  kb_id: number;
  filename: string;
  page_no: number;
  heading_path: string;
  snippet: string;
  parent_content: string;
  dense_rank: number | null;
  dense_score: number | null;
  bm25_rank: number | null;
  bm25_score: number | null;
  rrf_score: number | null;
  rerank_score: number | null;
}

export interface CandidateChunkItem {
  chunk_id: number;
  parent_id: number;
  doc_id: number;
  kb_id: number;
  filename: string;
  page_no: number;
  heading_path: string;
  content: string;
  contextual_prefix: string;
  parent_content: string;
  dense_rank: number | null;
  dense_score: number | null;
  bm25_rank: number | null;
  bm25_score: number | null;
  rrf_score: number | null;
  rerank_score: number | null;
}

export interface DebugRetrieveRequest {
  query: string;
  kb_ids?: number[] | null;
  retrieval_mode: RetrievalMode;
  use_rerank: boolean;
  top_k?: number;
  top_n?: number;
  refusal_threshold?: number | null;
  max_per_doc?: number | null;
  use_query_rewrite?: boolean;
}

export interface DebugRetrieveResponse {
  query: string;
  retrieval_mode: RetrievalMode;
  use_rerank: boolean;
  bm25_backend: string;
  top_score: number | null;
  is_refused: boolean;
  refusal_reason: string;
  rewritten_queries?: string[];
  timings_ms: Record<string, number>;
  dense_candidates: CandidateChunkItem[];
  bm25_candidates: CandidateChunkItem[];
  fused_candidates: CandidateChunkItem[];
  final_candidates: CandidateChunkItem[];
}

export interface ChatRequestPayload {
  question: string;
  kb_ids?: number[] | null;
  retrieval_mode: RetrievalMode;
  use_rerank: boolean;
  use_parent_context: boolean;
  top_k?: number;
  top_n?: number;
  refusal_threshold?: number | null;
  max_per_doc?: number | null;
  use_query_rewrite?: boolean;
  use_semantic_cache?: boolean;
  user_id?: string;
}

export interface QALogItem {
  id: number;
  user_id: string;
  kb_ids: number[];
  question: string;
  answer: string;
  retrieval_mode: string;
  use_rerank: boolean;
  is_refused: boolean;
  top_score: number | null;
  citations_json: CitationItem[];
  metrics_json: Record<string, number>;
  latency_ms: number;
  trace_id: string;
  feedback?: number;
  feedback_note?: string;
  resolved_status?: string;
  created_at: string;
}

export interface HotQuestionItem {
  question: string;
  ask_count: number;
  up_count: number;
  down_count: number;
  refusal_count: number;
  avg_top_score: number | null;
  avg_latency_ms: number;
  last_asked_at: string;
  sample_log_id: number;
}

export interface KnowledgeGapItem {
  question: string;
  ask_count: number;
  down_count: number;
  refusal_count: number;
  avg_top_score: number | null;
  priority: number;
  gap_reason: string;
  sample_answer: string;
  feedback_note: string;
  log_ids: number[];
  kb_ids: number[];
}

export interface OptimizationSuggestion {
  severity: 'high' | 'medium' | 'info';
  category: string;
  title: string;
  detail: string;
}

export interface OptimizationOverviewResponse {
  summary: {
    total_queries: number;
    up_count: number;
    down_count: number;
    refusal_count: number;
    satisfaction_rate: number | null;
    refusal_rate: number;
    open_gaps: number;
    resolved_gaps: number;
    duplicate_docs: number;
  };
  cache_stats?: {
    entries: number;
    total_hits: number;
  };
  hot_questions: HotQuestionItem[];
  knowledge_gaps: KnowledgeGapItem[];
  suggestions: OptimizationSuggestion[];
}

export interface ContactTranscriptItem {
  role: 'user' | 'assistant';
  content: string;
}

export interface ContactRequestItem {
  id: number;
  name: string;
  contact: string;
  message: string;
  transcript_json: ContactTranscriptItem[];
  page_url: string;
  language: string;
  source: string;
  status: 'new' | 'triaged' | 'in_progress' | 'replied' | 'closed';
  ai_category: string;
  ai_urgency: string;
  ai_summary: string;
  ai_suggested_reply: string;
  ai_error: string;
  notified_at: string | null;
  created_at: string;
  updated_at: string;
}

function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  try {
    const adminKey = localStorage.getItem('huida_admin_key');
    const widgetKey = localStorage.getItem('huida_widget_key');
    if (adminKey) headers['X-Admin-Key'] = adminKey;
    if (widgetKey) headers['X-Widget-Key'] = widgetKey;
  } catch {
    // ignore storage access errors
  }
  return headers;
}

function hasGatewaySession(): boolean {
  try {
    return Boolean(localStorage.getItem('huida_gateway_jwt'));
  } catch {
    return false;
  }
}

function gatewayAuthHeaders(): Record<string, string> {
  try {
    const token = localStorage.getItem('huida_gateway_jwt');
    return token ? { Authorization: `Bearer ${token}` } : {};
  } catch {
    return {};
  }
}

async function requestJsonAt<T>(base: string, path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${base}${path}`, {
    ...init,
    headers: {
      ...getAuthHeaders(),
      ...gatewayAuthHeaders(),
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers || {}),
    },
  });
  if (!resp.ok) {
    let detail = `${resp.status} ${resp.statusText}`;
    try {
      const errData = await resp.json();
      if (errData?.detail) detail = String(errData.detail);
    } catch {
      // ignore parse error
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  return requestJsonAt(RAG_BASE, path, init);
}

export function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health');
}

export async function listKbs(): Promise<KnowledgeBaseItem[]> {
  const base = hasGatewaySession() ? GATEWAY_BASE : RAG_BASE;
  const res = await requestJsonAt<{ items: KnowledgeBaseItem[] }>(base, '/kbs');
  return res.items;
}

export async function createKb(payload: {
  name: string;
  description?: string;
  department_code?: string;
}): Promise<KnowledgeBaseItem> {
  const res = await requestJson<{ item: KnowledgeBaseItem }>('/kbs', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  return res.item;
}

export async function listDocuments(kbId?: number): Promise<DocumentItem[]> {
  const query = kbId ? `?kb_id=${kbId}` : '';
  const res = await requestJson<{ items: DocumentItem[] }>(`/documents${query}`);
  return res.items;
}

export async function uploadDocument(params: {
  file: File;
  kb_id: number;
  parse_engine: ParseEngine;
  chunk_strategy: ChunkStrategy;
  security_level?: 1 | 2 | 3;
  max_pages?: number | null;
  async_mode?: boolean;
  dedup_strategy?: 'skip' | 'replace' | 'allow';
}): Promise<Record<string, any>> {
  const form = new FormData();
  form.append('file', params.file);
  form.append('kb_id', String(params.kb_id));
  form.append('parse_engine', params.parse_engine);
  form.append('chunk_strategy', params.chunk_strategy);
  form.append('security_level', String(params.security_level ?? 1));
  form.append('async_mode', String(Boolean(params.async_mode)));
  if (params.dedup_strategy) {
    form.append('dedup_strategy', params.dedup_strategy);
  }
  if (params.max_pages && params.max_pages > 0) {
    form.append('max_pages', String(params.max_pages));
  }
  return requestJson<Record<string, any>>('/documents/upload', {
    method: 'POST',
    body: form,
  });
}

export function getDocumentChunks(docId: number): Promise<DocumentChunksResponse> {
  return requestJson<DocumentChunksResponse>(`/documents/${docId}/chunks`);
}

export function deleteDocument(docId: number): Promise<{ deleted: boolean; doc_id: number }> {
  return requestJson<{ deleted: boolean; doc_id: number }>(`/documents/${docId}`, {
    method: 'DELETE',
  });
}

export function debugRetrieve(payload: DebugRetrieveRequest): Promise<DebugRetrieveResponse> {
  return requestJson<DebugRetrieveResponse>('/debug/retrieve', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export interface AblationRow {
  group: string;
  label: string;
  parse_mode: string;
  chunk_strategy: string;
  retrieval_mode: string;
  use_rerank: boolean;
  sample_size: number;
  recall_at_5: number;
  scanned_recall_at_5: number;
  mrr_at_5: number;
  ndcg_at_5: number;
  context_precision: number | null;
  context_recall: number | null;
  faithfulness: number | null;
  response_relevancy: number | null;
  citation_rate: number;
  refusal_precision: number;
  refusal_recall: number;
  refusal_f1: number;
  avg_retrieval_ms: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
}

export interface EvalSummaryResponse {
  available: boolean;
  summary: {
    generated_at: string;
    sample_size: number;
    bm25_backend: string;
    llm_model: string;
    embedding_model: string;
    rerank_model: string;
    judge_model: string | null;
    results: AblationRow[];
  } | null;
}

export async function listQaLogs(limit = 50): Promise<QALogItem[]> {
  const res = await requestJson<{ items: QALogItem[] }>(`/logs?limit=${limit}`);
  return res.items;
}

export function getEvalSummary(): Promise<EvalSummaryResponse> {
  return requestJson<EvalSummaryResponse>('/eval/summary');
}

export function submitQaFeedback(logId: number, rating: -1 | 0 | 1, note = ''): Promise<{ updated: boolean }> {
  return requestJson<{ updated: boolean }>(`/logs/${logId}/feedback`, {
    method: 'POST',
    body: JSON.stringify({ rating, note }),
  });
}

export function getOptimizationOverview(limit = 500): Promise<OptimizationOverviewResponse> {
  return requestJson<OptimizationOverviewResponse>(`/optimization/overview?limit=${limit}`);
}

export function draftFaqAnswer(payload: {
  question: string;
  kb_ids?: number[];
  feedback_note?: string;
}): Promise<{ question: string; draft_answer: string }> {
  return requestJson<{ question: string; draft_answer: string }>('/optimization/draft-faq', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function learnFaqEntry(payload: {
  kb_id: number;
  question: string;
  standard_answer: string;
  log_ids: number[];
}): Promise<Record<string, any>> {
  return requestJson<Record<string, any>>('/optimization/learn-faq', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function ignoreKnowledgeGap(logIds: number[]): Promise<{ ignored: number }> {
  return requestJson<{ ignored: number }>('/optimization/ignore-gap', {
    method: 'POST',
    body: JSON.stringify({ log_ids: logIds }),
  });
}

export function clearSemanticCache(kbId?: number): Promise<{ cleared: number; kb_id: number | null }> {
  const q = kbId ? `?kb_id=${kbId}` : '';
  return requestJson<{ cleared: number; kb_id: number | null }>(`/cache/clear${q}`, {
    method: 'POST',
  });
}

export interface StreamChatCallbacks {
  onStatus?: (data: { stage: string; message: string }) => void;
  onCitations?: (data: {
    citations: CitationItem[];
    is_refused: boolean;
    top_score: number | null;
    bm25_backend: string;
    timings_ms: Record<string, number>;
    cache_hit?: boolean;
    cache_similarity?: number;
    rewritten_queries?: string[];
  }) => void;
  onDelta?: (content: string) => void;
  onDone?: (data: {
    log_id: number;
    is_refused: boolean;
    timings_ms: Record<string, number>;
    model: string;
    cache_hit?: boolean;
    cache_similarity?: number;
  }) => void;
  onError?: (message: string) => void;
}

/**
 * 消费 FastAPI POST /api/v1/chat/stream 的标准 SSE 流（status -> citations -> delta -> done / error）
 */
export async function streamChat(
  payload: ChatRequestPayload,
  callbacks: StreamChatCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const useGateway = hasGatewaySession();
  const endpoint = useGateway ? `${GATEWAY_BASE}/chat/stream` : `${RAG_BASE}/chat/stream`;
  const resp = await fetch(endpoint, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(useGateway ? gatewayAuthHeaders() : getAuthHeaders()),
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!resp.ok || !resp.body) {
    let detail = `${resp.status} ${resp.statusText}`;
    try {
      const errData = await resp.json();
      if (errData?.detail) detail = String(errData.detail);
    } catch {
      // ignore
    }
    throw new Error(`流式问答请求失败：${detail}`);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';
  let streamError: string | null = null;

  const dispatchBlock = (rawBlock: string) => {
    const lines = rawBlock.split(/\r?\n/);
    let eventName = 'message';
    const dataLines: string[] = [];
    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (!dataLines.length) return;
    const dataStr = dataLines.join('\n');
    try {
      const parsed = JSON.parse(dataStr);
      if (eventName === 'status') callbacks.onStatus?.(parsed);
      else if (eventName === 'citations') callbacks.onCitations?.(parsed);
      else if (eventName === 'delta') callbacks.onDelta?.(parsed.content ?? '');
      else if (eventName === 'done') callbacks.onDone?.(parsed);
      else if (eventName === 'error') {
        const errMsg = String(parsed?.message || '流式生成发生异常');
        streamError = errMsg;
        callbacks.onError?.(errMsg);
      }
    } catch {
      // ignore malformed chunk
    }
  };

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split(/\r?\n\r?\n/);
      buffer = blocks.pop() ?? '';
      for (const block of blocks) {
        if (block.trim()) dispatchBlock(block);
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) {
      dispatchBlock(buffer);
    }
  } finally {
    reader.releaseLock();
  }
  if (streamError) {
    throw new Error(streamError);
  }
}

export async function listContactRequests(params: {
  status?: string;
  limit?: number;
  offset?: number;
}): Promise<{ items: ContactRequestItem[]; limit: number; offset: number }> {
  const query = new URLSearchParams();
  if (params.status) query.set('status', params.status);
  query.set('limit', String(params.limit ?? 50));
  query.set('offset', String(params.offset ?? 0));
  return requestJson(`/contact?${query.toString()}`);
}

export async function updateContactRequest(
  id: number,
  status: ContactRequestItem['status'],
): Promise<{ item: { id: number; status: string; updated_at: string } }> {
  return requestJson(`/contact/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  });
}

export async function downloadContactRequestsCsv(): Promise<void> {
  const resp = await fetch(`${RAG_BASE}/contact/export.csv`, { headers: getAuthHeaders() });
  if (!resp.ok) {
    throw new Error(`${resp.status} ${resp.statusText}`);
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'contact-requests.csv';
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
