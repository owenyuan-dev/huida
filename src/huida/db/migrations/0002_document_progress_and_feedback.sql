-- 0002: 兼容旧库补齐文档进度、密级、反馈字段与状态索引（幂等）
ALTER TABLE documents ADD COLUMN IF NOT EXISTS processed_pages INT NOT NULL DEFAULT 0;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS ocr_pages INT NOT NULL DEFAULT 0;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS storage_path TEXT DEFAULT '';
ALTER TABLE documents ADD COLUMN IF NOT EXISTS security_level SMALLINT NOT NULL DEFAULT 1;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS source_url TEXT DEFAULT '';
ALTER TABLE qa_logs ADD COLUMN IF NOT EXISTS feedback SMALLINT NOT NULL DEFAULT 0;
ALTER TABLE qa_logs ADD COLUMN IF NOT EXISTS feedback_note TEXT DEFAULT '';
ALTER TABLE qa_logs ADD COLUMN IF NOT EXISTS resolved_status VARCHAR(24) NOT NULL DEFAULT 'open';
CREATE INDEX IF NOT EXISTS idx_documents_kb_hash ON documents(kb_id, file_hash);
CREATE INDEX IF NOT EXISTS idx_documents_kb_security ON documents(kb_id, security_level);
CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);
