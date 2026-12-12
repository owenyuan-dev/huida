# Frontend Widget Optimization Report

## 1. Build Analysis

### Tools Used
- **Build Tool**: Vite (Rollup)
- **Analysis Tool**: `rollup-plugin-visualizer` (generates `stats.html`)
- **Minification**: `esbuild` (default)

### Initial State (Pre-optimization)
- **JS Bundle**: ~1.24 MB (Parsed)
- **CSS Bundle**: ~1.5 MB (Parsed)
- **Primary Issue**: 
  - **CSS**: Extremely large due to `katex` (imported by `FilePreview`) inlining base64 fonts.
  - **JS**: `highlight.js` importing all languages by default.

### Current State (Post-optimization)
- **JS Bundle**: 296.06 kB (UMD)
- **CSS Bundle**: 27.89 kB
- **Build Time**: ~1.6s

## 2. Optimization Actions Taken

### CSS Optimization (Massive Reduction)
- **Removal of Heavy Dependencies**: 
  - The `FilePreview` component (which imports `katex` and `katex.min.css`) was migrated to `@huida/common` and is **not currently used** by the main widget (`App.vue`).
  - **Result**: CSS bundle size dropped from **~1.5 MB** to **~28 KB** (98% reduction).
  - **Note**: If file preview functionality is re-introduced, consider loading `katex` from CDN or only when needed.

### JS Optimization
- **Modular Import of Highlight.js**: 
  - Switched from `import hljs from 'highlight.js'` (all languages) to `import hljs from 'highlight.js/lib/core'`.
  - Registered only common languages: `javascript`, `typescript`, `python`, `bash`, `json`, `xml`, `html`, `css`, `sql`, `java`, `cpp`, `go`, `markdown`, `yaml`.
  - **Result**: JS bundle size significantly reduced.

### Metric Comparison

| Metric | Before Optimization | After Optimization | Reduction |
|--------|---------------------|--------------------|-----------|
| **JS Size (Parsed)** | ~1241 kB | 296 kB | **-76%** |
| **CSS Size** | ~1500 kB | 28 kB | **-98%** |

## 3. Further Optimization Suggestions

### CSS / KaTeX (If Re-introduced)
- If `FilePreview` is added back:
  1. **External Styles**: Load KaTeX CSS from a CDN (e.g., jsDelivr) instead of bundling it.
     ```html
     <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.css">
     ```
  2. **Font Extraction**: Configure Vite to emit fonts as separate files instead of inlining them in CSS.

### Dependency Management
- **Vue**: Currently bundled (`^3.5.26`). If the host page already uses Vue, consider externalizing it (`rollupOptions.external: ['vue']`) to save ~50KB (gzipped).
- **Markdown-it**: Used for rendering. Ensure only necessary plugins are imported.

### Deliverables
- `dist/ai-chat-widget.umd.js`: Optimized UMD bundle.
- `dist/style.css`: Optimized CSS.
- `stats.html`: Bundle visualization report.
