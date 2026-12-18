# Knowledge Base User Guide

## 1. Knowledge base management

### Create a knowledge base
On the knowledge-base list page, click **New knowledge base**, then fill in name, description, and priority.

### Enable / disable
Use the status toggle in the list.
- **Disabled**: no document in the KB participates in RAG retrieval.
- **Enabled**: normal service.

### Filter and sort
- **Filter** by name and status.
- **Sort** by creation time or document count via table headers.

## 2. Document management

### Upload documents
Open a knowledge base and use drag-and-drop upload.
- **Supported formats**:
  - Documents: PDF, Word (DOC/DOCX), PPT (PPT/PPTX), TXT, Markdown
  - Images: JPG, PNG, GIF, BMP, WebP (automatic OCR)
- **Limit**: 100 MB per file.

### Document status
- **Single**: toggle one document in the list.
- **Batch**: select multiple documents and use batch enable/disable.
- **Effect**: disabled documents are excluded from AI answers.

### Preview and delete
- **Preview** parsed text.
- **Delete** with a confirmation step.

### Chunk editing
For parsed documents, open **Chunk management** to inspect, edit, or delete chunks. This is useful when OCR or parsing produced errors.

## 3. Performance notes
- Large files up to 100 MB are supported; parsing can take time.
- OCR is CPU/GPU intensive; upload large image sets in batches.
- Duplicate files are detected by content hash and skipped.
