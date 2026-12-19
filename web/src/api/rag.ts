/**
 * huida 后端 API 与 SSE 流式客户端
 * 开发期通过 Vite 代理 /rag-api -> http://127.0.0.1:8000
 * 生产期通过 Nginx 反向代理 /rag-api -> backend:8000（或 Phase 2 Spring Boot 网关）
 */

import {
  getGatewayAuthHeader,
  getStoredCredentialHeaders,
  hasGatewaySession,
  requestJsonAt,
} from '@/lib/http';
import { consumeSse } from '@/lib/sse';
import type { components } from './openapi';

type ApiChatRequest = components['schemas']['ChatRequest'];
type ApiDebugRetrieveRequest = components['schemas']['DebugRetrieveRequest'];
type ApiKnowledgeBaseCreate = components['schemas']['KnowledgeBaseCreate'];

const RAG_BASE = '/rag-api/api/v1';
const GATEWAY_BASE = '/gateway-api/api/gateway';
const ADMIN_GATEWAY_BASE = '/gateway-api/api/gateway/admin';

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

export type DebugRetrieveRequest = Partial<ApiDebugRetrieveRequest> &
  Pick<ApiDebugRetrieveRequest, 'query'>;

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

export type ChatRequestPayload = Partial<ApiChatRequest> & Pick<ApiChatRequest, 'question'>;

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

function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  return requestJsonAt(RAG_BASE, path, init);
}

function adminRequestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const base = hasGatewaySession() ? ADMIN_GATEWAY_BASE : RAG_BASE;
  return requestJsonAt(base, path, init);
}

export function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health');
}

export async function listKbs(): Promise<KnowledgeBaseItem[]> {
  const base = hasGatewaySession() ? GATEWAY_BASE : RAG_BASE;
  const res = await requestJsonAt<{ items: KnowledgeBaseItem[] }>(base, '/kbs');
  return res.items;
}

export type KnowledgeBaseCreatePayload = Partial<ApiKnowledgeBaseCreate> &
  Pick<ApiKnowledgeBaseCreate, 'name'>;

export async function createKb(payload: KnowledgeBaseCreatePayload): Promise<KnowledgeBaseItem> {
  const res = await adminRequestJson<{ item: KnowledgeBaseItem }>('/kbs', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  return res.item;
}

export async function listDocuments(kbId?: number): Promise<DocumentItem[]> {
  const query = kbId ? `?kb_id=${kbId}` : '';
  const res = await adminRequestJson<{ items: DocumentItem[] }>(`/documents${query}`);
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
  return adminRequestJson<Record<string, any>>('/documents/upload', {
    method: 'POST',
    body: form,
  });
}

export function getDocumentChunks(docId: number): Promise<DocumentChunksResponse> {
  return adminRequestJson<DocumentChunksResponse>(`/documents/${docId}/chunks`);
}

export function retryDocument(docId: number): Promise<{ document_id: number; status: string; retried: boolean }> {
  return adminRequestJson<{ document_id: number; status: string; retried: boolean }>(
    `/documents/${docId}/retry`,
    { method: 'POST' }
  );
}

export function deleteDocument(docId: number): Promise<{ deleted: boolean; doc_id: number }> {
  return adminRequestJson<{ deleted: boolean; doc_id: number }>(`/documents/${docId}`, {
    method: 'DELETE',
  });
}

export function debugRetrieve(payload: DebugRetrieveRequest): Promise<DebugRetrieveResponse> {
  return adminRequestJson<DebugRetrieveResponse>('/debug/retrieve', {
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
  const res = await adminRequestJson<{ items: QALogItem[] }>(`/logs?limit=${limit}`);
  return res.items;
}

export function getEvalSummary(): Promise<EvalSummaryResponse> {
  return adminRequestJson<EvalSummaryResponse>('/eval/summary');
}

export function submitQaFeedback(logId: number, rating: -1 | 0 | 1, note = ''): Promise<{ updated: boolean }> {
  const path = `/logs/${logId}/feedback`;
  const init = {
    method: 'POST',
    body: JSON.stringify({ rating, note }),
  } satisfies RequestInit;
  return hasGatewaySession() ? adminRequestJson(path, init) : requestJson(path, init);
}

export function getOptimizationOverview(limit = 500): Promise<OptimizationOverviewResponse> {
  return adminRequestJson<OptimizationOverviewResponse>(`/optimization/overview?limit=${limit}`);
}

export function draftFaqAnswer(payload: {
  question: string;
  kb_ids?: number[];
  feedback_note?: string;
}): Promise<{ question: string; draft_answer: string }> {
  return adminRequestJson<{ question: string; draft_answer: string }>('/optimization/draft-faq', {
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
  return adminRequestJson<Record<string, any>>('/optimization/learn-faq', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function ignoreKnowledgeGap(logIds: number[]): Promise<{ ignored: number }> {
  return adminRequestJson<{ ignored: number }>('/optimization/ignore-gap', {
    method: 'POST',
    body: JSON.stringify({ log_ids: logIds }),
  });
}

export function clearSemanticCache(kbId?: number): Promise<{ cleared: number; kb_id: number | null }> {
  const q = kbId ? `?kb_id=${kbId}` : '';
  return adminRequestJson<{ cleared: number; kb_id: number | null }>(`/cache/clear${q}`, {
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
      ...(useGateway ? getGatewayAuthHeader() : getStoredCredentialHeaders()),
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

  let streamError: string | null = null;

  await consumeSse(resp, ({ event, data }) => {
    try {
      const parsed = JSON.parse(data);
      if (event === 'status') callbacks.onStatus?.(parsed);
      else if (event === 'citations') callbacks.onCitations?.(parsed);
      else if (event === 'delta') callbacks.onDelta?.(parsed.content ?? '');
      else if (event === 'done') callbacks.onDone?.(parsed);
      else if (event === 'error') {
        const errMsg = String(parsed?.message || '流式生成发生异常');
        streamError = errMsg;
        callbacks.onError?.(errMsg);
      }
    } catch {
      // ignore malformed chunk
    }
  });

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
  return adminRequestJson(`/contact?${query.toString()}`);
}

export async function updateContactRequest(
  id: number,
  status: ContactRequestItem['status'],
): Promise<{ item: { id: number; status: string; updated_at: string } }> {
  return adminRequestJson(`/contact/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  });
}

export async function downloadContactRequestsCsv(): Promise<void> {
  const useGateway = hasGatewaySession();
  const base = useGateway ? ADMIN_GATEWAY_BASE : RAG_BASE;
  const headers = useGateway ? getGatewayAuthHeader() : getStoredCredentialHeaders();
  const resp = await fetch(`${base}/contact/export.csv`, { headers });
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
