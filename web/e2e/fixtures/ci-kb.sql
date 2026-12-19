-- CI E2E 种子：知识库、已完成文档、父子切片、线索
-- 注意：e2e-upload-dedup.md 的 file_hash 与 e2e/fixtures/e2e-upload-dedup.md 内容一致；
-- 修改该文件后需重新执行 `sha256sum web/e2e/fixtures/e2e-upload-dedup.md` 并更新此处。

INSERT INTO knowledge_bases (name, description, department_code)
VALUES ('默认企业知识库', 'CI E2E fixture', 'default')
ON CONFLICT (name) DO NOTHING;

INSERT INTO documents (
  kb_id, filename, file_hash, page_count, processed_pages, ocr_pages,
  parse_engine, chunk_strategy, parsed_markdown, storage_path, status
)
SELECT kb.id, 'e2e-upload-dedup.md',
       '2fe75474b7ace30d84d3a27573e98179e349d9f55f3e8313e6eff8a91cd71ef1',
       1, 1, 0, 'smart_auto', 'parent_child',
       '<!-- Page 1 -->' || E'\n' || '## 入职指南' || E'\n' || '新员工请在一周内完成入职培训。',
       '', 'completed'
FROM knowledge_bases kb
WHERE kb.name = '默认企业知识库'
  AND NOT EXISTS (SELECT 1 FROM documents d WHERE d.filename = 'e2e-upload-dedup.md');

INSERT INTO parent_chunks (doc_id, kb_id, chunk_index, heading_path, page_start, page_end, content)
SELECT d.id, d.kb_id, 0, '入职指南', 1, 1, '新员工请在一周内完成入职培训，并在一周内完成账号开通与安全培训。'
FROM documents d
WHERE d.filename = 'e2e-upload-dedup.md'
  AND NOT EXISTS (SELECT 1 FROM parent_chunks p WHERE p.doc_id = d.id AND p.chunk_index = 0);

INSERT INTO child_chunks (
  parent_id, doc_id, kb_id, chunk_index, page_no, heading_path,
  content, contextual_prefix, search_text, embedding
)
SELECT p.id, p.doc_id, p.kb_id, 0, 1, '入职指南',
       '新员工请在一周内完成入职培训，并在一周内完成账号开通与安全培训。', '',
       '新员工请在一周内完成入职培训，并在一周内完成账号开通与安全培训。', NULL
FROM parent_chunks p
JOIN documents d ON d.id = p.doc_id
WHERE d.filename = 'e2e-upload-dedup.md' AND p.chunk_index = 0
  AND NOT EXISTS (SELECT 1 FROM child_chunks c WHERE c.parent_id = p.id);

INSERT INTO contact_requests (name, contact, message, status, ai_category, ai_urgency, ai_summary)
SELECT 'CI 线索测试', 'ci-e2e@example.com', '我们希望了解企业版私有化部署报价与实施周期。',
       'new', 'sales', 'high', 'CI 种子线索：咨询私有化报价'
WHERE NOT EXISTS (SELECT 1 FROM contact_requests WHERE contact = 'ci-e2e@example.com');
