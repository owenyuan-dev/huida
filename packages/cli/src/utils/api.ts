import { openAsBlob, statSync } from 'fs';
import { basename } from 'path';
import type {
  CLIConfig,
  ChunkStrategy,
  DedupStrategy,
  DocumentSummary,
  KnowledgeBaseSummary,
  ParseEngine,
  RetrievalMode,
  RetrieveCandidate,
  SecurityLevel,
  UploadResult
} from '../types/config';

const MAX_UPLOAD_BYTES = 100 * 1024 * 1024;

export class APIClient {
  private config: CLIConfig;

  constructor(config: CLIConfig) {
    this.config = config;
  }

  private get baseUrl(): string {
    return this.config.apiEndpoint.replace(/\/+$/, '');
  }

  private authHeaders(): Record<string, string> {
    const headers: Record<string, string> = {};
    if (this.config.adminApiKey) {
      headers['X-Admin-Key'] = this.config.adminApiKey;
    }
    return headers;
  }

  private async requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
    const timeoutMs = Math.max(1000, Number(this.config.timeout) || 60000);
    const resp = await fetch(`${this.baseUrl}${path}`, {
      ...init,
      headers: {
        ...this.authHeaders(),
        ...(init.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...(init.headers as Record<string, string> | undefined)
      },
      signal: AbortSignal.timeout(timeoutMs)
    });

    if (!resp.ok) {
      let detail = `HTTP ${resp.status} ${resp.statusText}`;
      try {
        const err = (await resp.json()) as { detail?: string; message?: string };
        if (err.detail) detail = err.detail;
        else if (err.message) detail = err.message;
      } catch {
        // ignore JSON parse error
      }
      throw new Error(detail);
    }
    return (await resp.json()) as T;
  }

  async listKnowledgeBases(): Promise<KnowledgeBaseSummary[]> {
    const res = await this.requestJson<{ items: KnowledgeBaseSummary[] }>('/kbs');
    return res.items || [];
  }

  async listDocuments(kbId?: number): Promise<DocumentSummary[]> {
    const query = kbId ? `?kb_id=${kbId}` : '';
    const res = await this.requestJson<{ items: DocumentSummary[] }>(`/documents${query}`);
    return res.items || [];
  }

  async uploadFile(
    filePath: string,
    options: {
      kbId?: number;
      securityLevel?: SecurityLevel;
      parseEngine?: ParseEngine;
      chunkStrategy?: ChunkStrategy;
      dedupStrategy?: DedupStrategy;
      asyncMode?: boolean;
    } = {}
  ): Promise<UploadResult> {
    const st = statSync(filePath);
    if (st.size > MAX_UPLOAD_BYTES) {
      throw new Error(`文件体积超过 100MB 上限（当前 ${(st.size / (1024 * 1024)).toFixed(1)} MB）`);
    }
    const blob = await openAsBlob(filePath);
    const form = new FormData();
    form.append('file', blob, basename(filePath));
    form.append('kb_id', String(options.kbId ?? this.config.defaultKbId));
    form.append('security_level', String(options.securityLevel ?? this.config.defaultSecurityLevel));
    form.append('parse_engine', options.parseEngine ?? this.config.defaultParseEngine);
    form.append('chunk_strategy', options.chunkStrategy ?? this.config.defaultChunkStrategy);
    form.append('dedup_strategy', options.dedupStrategy ?? 'skip');
    form.append('async_mode', String(Boolean(options.asyncMode)));

    return this.requestJson<UploadResult>('/documents/upload', {
      method: 'POST',
      body: form
    });
  }

  async searchDocuments(
    query: string,
    options: {
      kbIds?: number[];
      topK?: number;
      topN?: number;
      retrievalMode?: RetrievalMode;
      useRerank?: boolean;
    } = {}
  ): Promise<{
    candidates: RetrieveCandidate[];
    isRefused: boolean;
    topScore: number | null;
    bm25Backend: string;
  }> {
    const res = await this.requestJson<{
      final_candidates: RetrieveCandidate[];
      is_refused: boolean;
      top_score: number | null;
      bm25_backend: string;
    }>('/debug/retrieve', {
      method: 'POST',
      body: JSON.stringify({
        query,
        kb_ids: options.kbIds && options.kbIds.length > 0 ? options.kbIds : null,
        retrieval_mode: options.retrievalMode ?? 'hybrid',
        use_rerank: options.useRerank ?? true,
        top_k: options.topK ?? 20,
        top_n: options.topN ?? 5
      })
    });
    return {
      candidates: res.final_candidates || [],
      isRefused: Boolean(res.is_refused),
      topScore: res.top_score,
      bm25Backend: res.bm25_backend
    };
  }

  async removeDocument(docId: number): Promise<{ deleted: boolean; doc_id: number }> {
    return this.requestJson<{ deleted: boolean; doc_id: number }>(`/documents/${docId}`, {
      method: 'DELETE'
    });
  }

  async getStats(): Promise<{
    kbCount: number;
    documentCount: number;
    chunkCount: number;
    knowledgeBases: KnowledgeBaseSummary[];
  }> {
    const kbs = await this.listKnowledgeBases();
    const documentCount = kbs.reduce((sum, kb) => sum + (kb.doc_count || 0), 0);
    const chunkCount = kbs.reduce((sum, kb) => sum + (kb.chunk_count || 0), 0);
    return {
      kbCount: kbs.length,
      documentCount,
      chunkCount,
      knowledgeBases: kbs
    };
  }

  updateConfig(config: Partial<CLIConfig>): void {
    this.config = { ...this.config, ...config };
  }
}
