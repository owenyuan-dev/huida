export type SecurityLevel = 1 | 2 | 3;
export type ParseEngine = 'smart_auto' | 'pymupdf' | 'vision_ocr';
export type ChunkStrategy = 'parent_child' | 'recursive' | 'contextual';
export type DedupStrategy = 'skip' | 'replace' | 'allow';
export type RetrievalMode = 'hybrid' | 'dense' | 'bm25';

export interface CLIConfig {
  apiEndpoint: string;
  adminApiKey?: string;
  defaultKbId: number;
  defaultSecurityLevel: SecurityLevel;
  defaultParseEngine: ParseEngine;
  defaultChunkStrategy: ChunkStrategy;
  timeout: number;
}

export interface KnowledgeBaseSummary {
  id: number;
  name: string;
  description: string;
  department_code: string;
  doc_count: number;
  chunk_count: number;
}

export interface DocumentSummary {
  id: number;
  kb_id: number;
  filename: string;
  security_level?: number;
  page_count: number;
  chunk_count: number;
  status: string;
}

export interface RetrieveCandidate {
  chunk_id: number;
  doc_id: number;
  kb_id: number;
  filename: string;
  page_no: number;
  heading_path: string;
  content: string;
  rerank_score: number | null;
  rrf_score: number | null;
}

export interface UploadResult {
  filename: string;
  doc_id?: number;
  page_count?: number;
  child_count?: number;
  deduplicated?: boolean;
  async_mode?: boolean;
  message?: string;
}
