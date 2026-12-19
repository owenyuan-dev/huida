INSERT INTO knowledge_bases (name, description, department_code)
VALUES ('默认企业知识库', 'CI E2E fixture', 'default')
ON CONFLICT (name) DO NOTHING;
