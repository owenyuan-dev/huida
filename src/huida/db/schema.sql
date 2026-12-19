-- ============================================================
-- Huida（慧答）核心数据库表结构（ParadeDB / PostgreSQL 18）
-- 单库一体化承载：业务元数据 + pgvector 稠密索引 + pg_search 中文 BM25 索引
-- ============================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- 1. 知识库表（预留 department_code 供 Phase 2 Spring Boot RBAC 权限过滤）
CREATE TABLE IF NOT EXISTS knowledge_bases (
    id              BIGSERIAL PRIMARY KEY,
    name            VARCHAR(128) NOT NULL UNIQUE,
    description     TEXT DEFAULT '',
    department_code VARCHAR(64) DEFAULT 'default',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. 文档表
CREATE TABLE IF NOT EXISTS documents (
    id              BIGSERIAL PRIMARY KEY,
    kb_id           BIGINT NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
    filename        VARCHAR(255) NOT NULL,
    file_hash       VARCHAR(64) NOT NULL,
    page_count      INT NOT NULL DEFAULT 0,
    processed_pages INT NOT NULL DEFAULT 0,
    ocr_pages       INT NOT NULL DEFAULT 0,
    parse_engine    VARCHAR(32) NOT NULL DEFAULT 'smart_auto',
    chunk_strategy  VARCHAR(32) NOT NULL DEFAULT 'parent_child',
    security_level  SMALLINT NOT NULL DEFAULT 1 CHECK (security_level BETWEEN 1 AND 3),
    parsed_markdown TEXT DEFAULT '',
    storage_path    TEXT DEFAULT '',
    source_url      TEXT DEFAULT '',
    status          VARCHAR(32) NOT NULL DEFAULT 'pending',
    error_message   TEXT DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_documents_kb_id ON documents(kb_id);
CREATE INDEX IF NOT EXISTS idx_documents_kb_hash ON documents(kb_id, file_hash);
CREATE INDEX IF NOT EXISTS idx_documents_kb_security ON documents(kb_id, security_level);

-- 兼容已存在的旧库：增量补充 source_url 列
ALTER TABLE documents ADD COLUMN IF NOT EXISTS source_url TEXT DEFAULT '';

-- 3. 父块表（保留完整章节/段落语义，用于精排后的父块回溯）
CREATE TABLE IF NOT EXISTS parent_chunks (
    id              BIGSERIAL PRIMARY KEY,
    doc_id          BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    kb_id           BIGINT NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
    chunk_index     INT NOT NULL DEFAULT 0,
    heading_path    TEXT DEFAULT '',
    page_start      INT NOT NULL DEFAULT 1,
    page_end        INT NOT NULL DEFAULT 1,
    content         TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_parent_chunks_doc_id ON parent_chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_parent_chunks_kb_id ON parent_chunks(kb_id);

-- 4. 子块检索表（同时承载 pgvector HNSW 稠密向量索引与 ParadeDB 中文 BM25 索引）
CREATE TABLE IF NOT EXISTS child_chunks (
    id                BIGSERIAL PRIMARY KEY,
    parent_id         BIGINT NOT NULL REFERENCES parent_chunks(id) ON DELETE CASCADE,
    doc_id            BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    kb_id             BIGINT NOT NULL REFERENCES knowledge_bases(id) ON DELETE CASCADE,
    chunk_index       INT NOT NULL DEFAULT 0,
    page_no           INT NOT NULL DEFAULT 1,
    heading_path      TEXT DEFAULT '',
    content           TEXT NOT NULL,
    contextual_prefix TEXT DEFAULT '',
    search_text       TEXT NOT NULL,
    embedding         vector(1024),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_child_chunks_kb_id ON child_chunks(kb_id);
CREATE INDEX IF NOT EXISTS idx_child_chunks_doc_id ON child_chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_child_chunks_parent_id ON child_chunks(parent_id);
CREATE INDEX IF NOT EXISTS idx_child_chunks_embedding_hnsw
    ON child_chunks USING hnsw (embedding vector_cosine_ops);

-- 5. 问答与审计日志表（关联 Langfuse Trace ID 与 Phase 2 审计需求）
CREATE TABLE IF NOT EXISTS qa_logs (
    id                  BIGSERIAL PRIMARY KEY,
    user_id             VARCHAR(64) DEFAULT 'anonymous',
    kb_ids              BIGINT[] NOT NULL DEFAULT '{}',
    question            TEXT NOT NULL,
    answer              TEXT NOT NULL,
    retrieval_mode      VARCHAR(32) NOT NULL DEFAULT 'hybrid',
    use_rerank          BOOLEAN NOT NULL DEFAULT TRUE,
    is_refused          BOOLEAN NOT NULL DEFAULT FALSE,
    top_score           DOUBLE PRECISION,
    citations_json      JSONB NOT NULL DEFAULT '[]'::jsonb,
    metrics_json        JSONB NOT NULL DEFAULT '{}'::jsonb,
    latency_ms          INT NOT NULL DEFAULT 0,
    trace_id            VARCHAR(128) DEFAULT '',
    feedback            SMALLINT NOT NULL DEFAULT 0,
    feedback_note       TEXT DEFAULT '',
    resolved_status     VARCHAR(24) NOT NULL DEFAULT 'open',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_qa_logs_created_at ON qa_logs(created_at DESC);

-- 6. 高频问答语义缓存表（基于 pgvector 向量相似度 + 严格知识库权限键隔离）
CREATE TABLE IF NOT EXISTS semantic_cache (
    id              BIGSERIAL PRIMARY KEY,
    kb_ids_key      TEXT NOT NULL,
    question        TEXT NOT NULL,
    question_vec    vector(1024) NOT NULL,
    answer          TEXT NOT NULL,
    citations_json  JSONB NOT NULL DEFAULT '[]'::jsonb,
    top_score       DOUBLE PRECISION,
    model           VARCHAR(64) DEFAULT '',
    hit_count       INT NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_hit_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_semantic_cache_kb_key ON semantic_cache(kb_ids_key);
CREATE INDEX IF NOT EXISTS idx_semantic_cache_vec_hnsw
    ON semantic_cache USING hnsw (question_vec vector_cosine_ops);

-- 7. 公网联系表单与 AI 分诊记录（联系方式 + 对话上下文 + 通知状态）
CREATE TABLE IF NOT EXISTS contact_requests (
    id                  BIGSERIAL PRIMARY KEY,
    name                VARCHAR(80) NOT NULL,
    contact             VARCHAR(120) NOT NULL,
    message             TEXT NOT NULL,
    transcript_json     JSONB NOT NULL DEFAULT '[]'::jsonb,
    page_url            VARCHAR(500) DEFAULT '',
    language            VARCHAR(16) DEFAULT 'zh',
    source              VARCHAR(32) NOT NULL DEFAULT 'widget',
    status              VARCHAR(24) NOT NULL DEFAULT 'new',
    ai_category         VARCHAR(32) DEFAULT '',
    ai_urgency          VARCHAR(16) DEFAULT '',
    ai_summary          TEXT DEFAULT '',
    ai_suggested_reply  TEXT DEFAULT '',
    ai_error            TEXT DEFAULT '',
    notified_at         TIMESTAMPTZ,
    ip_hash             VARCHAR(64) DEFAULT '',
    user_agent          VARCHAR(300) DEFAULT '',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_contact_requests_status ON contact_requests(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_contact_requests_created_at ON contact_requests(created_at DESC);
