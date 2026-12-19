# Shadow DOM Widget & `huida-cli` Ingestion Guide

## 1. One-line `<script>` embed for OA / ERP (Shadow DOM isolation)

The admin console ships a single-file vanilla widget at `web/public/widget/huida-widget.js` (Shadow DOM + HTML escaping + SSE). The Vue engineering version lives in `packages/widget/` and builds to `dist/huida-widget.umd.js`:

```html
<script src="/widget/huida-widget.js"></script>
<script>
  window.HuidaWidget.mount('#kb-box', {     // omit the mount point to float on body
    apiBase: '/rag-api/api/v1',              // gateway mode: /gateway-api/api/gateway
    bearerToken: 'your-intranet-jwt',        // passed as an in-memory JS property only
    title: 'Huida Enterprise Knowledge Assistant',
    theme: 'light',                          // light | dark | auto
    kbIds: [1, 2]
  });
</script>
```

Local build:

```bash
pnpm --dir packages/widget install
pnpm --dir packages/widget build
```

## 2. `huida-cli` batch ingestion

`@huida/cli` uses Node.js 20+ native `fetch` / `FormData` / `openAsBlob` and batch-uploads `.pdf` / `.docx` / `.xlsx` / `.md` / `.txt` by knowledge base and security level:

```bash
# Build the CLI
pnpm --dir packages/cli install
pnpm --dir packages/cli build

# 1. Initialize endpoint (config file is chmod 0600; HUIDA_ADMIN_API_KEY also works)
node packages/cli/dist/bin/cli.js init

# 2. Batch ingest by department KB and security level
node packages/cli/dist/bin/cli.js add ./docs/policies --recursive --kb-id 2 --security-level 2

# 3. Inspect Hybrid RAG recall and rerank scores
node packages/cli/dist/bin/cli.js search "What is the manual approval threshold for large refunds?" --kb-ids 1,2 --top-n 5

# 4. Stats or delete
node packages/cli/dist/bin/cli.js stats
node packages/cli/dist/bin/cli.js remove 12
```
