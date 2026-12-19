# Knowledge Base API

All endpoints below are served by the Python AI engine under `/rag-api/api/v1` (direct `:8000/api/v1` in development). Admin endpoints require `X-Admin-Key` (or a Bearer admin key).

## 1. Knowledge bases

### List knowledge bases
- `GET /kbs`
- Response: `{ "items": [{ "id", "name", "description", "department_code", "created_at" }] }`

### Create a knowledge base
- `POST /kbs`
- Header: `X-Admin-Key: <ADMIN_API_KEY>`
- Body:
```json
{
  "name": "docs-en",
  "description": "Public English documentation",
  "department_code": "public"
}
```

## 2. Documents

### List documents
- `GET /documents?kb_id=<id>`
- Auth: admin or internal token
- Response includes `id`, `filename`, `file_hash`, `status`, `security_level`, `source_url`, `chunk_count`.

### Upload a document
- `POST /documents/upload`
- Header: `X-Admin-Key`
- Content-Type: `multipart/form-data`
- Fields:
  - `file`: PDF / DOCX / XLSX / MD / TXT
  - `kb_id`: target knowledge base
  - `parse_engine`: `smart_auto` | `pymupdf` | `vision_ocr`
  - `chunk_strategy`: `parent_child` | `recursive` | `contextual`
  - `security_level`: `1` public | `2` internal | `3` confidential
  - `source_url`: optional http/https citation URL (max 500 chars)
  - `dedup_strategy`: `skip` | `replace` | `allow`
  - `async_mode`: `true` for large files

### Document status / chunks / delete
- `GET /documents/{doc_id}/status`
- `GET /documents/{doc_id}/chunks`
- `DELETE /documents/{doc_id}`

## 3. Chat and contact

### Cited QA
- `POST /chat` (sync) or `POST /chat/stream` (SSE)
- Public widget header: `X-Widget-Key`
- Body: `question`, optional `language` (`zh`/`en`/`auto`), `kb_ids`, retrieval flags
- Response citations include `source_url` and `heading_path` for clickable sources.

### Contact form
- `POST /contact` with `X-Widget-Key`
- Body: `name`, `contact`, `message`, `consent`, optional `transcript`, `page_url`, `language`
- Admin list/update: `GET /contact`, `PATCH /contact/{id}`, `GET /contact/export.csv`
