/*
 * @Date: 2025-12-18 11:58:07
 * @LastEditors: yosan
 * @LastEditTime: 2025-12-22 17:20:57
 * @FilePath: /huida-service/packages/frontend-widget/vite.config.ts
 */
import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import { resolve } from 'path';
import { visualizer } from 'rollup-plugin-visualizer';

export default defineConfig({
  resolve: {
    alias: {
      '@huida/common': resolve(__dirname, '../common/src')
    }
  },
  plugins: [
    vue({
      customElement: true // Enable custom element mode if we want web components, but we are doing manual Shadow DOM mount usually or just standard Vue inside Shadow Root.
      // Wait, user asked for UMD/IIFE and Shadow DOM.
      // Using customElement: true compiles Vue components to Custom Elements, which is one way.
      // Or we can just mount a normal Vue app into a shadow root.
      // Let's stick to normal Vue and mount it manually into a shadow root in main.ts.
    }),
    visualizer({
      open: false,
      filename: 'stats.html',
      gzipSize: true,
      brotliSize: true
    })
  ],
  build: {
    sourcemap: true,
    minify: 'esbuild', // Use esbuild for minification (default)
    lib: {
      entry: resolve(__dirname, 'src/main.ts'),
      name: 'AiChatWidget',
      fileName: format => `ai-chat-widget.${format}.js`,
      formats: ['umd']
    },
    rollupOptions: {
      // Make sure to externalize deps that shouldn't be bundled into your library
      // But for a widget to be dropped in via script tag, we usually want to bundle Vue
      // OR expect Vue to be present globally.
      // User said "Embeddable chat component... support via <script> tag".
      // Usually this means it should be self-contained (bundle Vue).
      external: [],
      output: {
        globals: {
          // vue: 'Vue' // If we were externalizing it
        }
      }
    },
    // Ensure CSS is injected or emitted
    cssCodeSplit: false // Put CSS in JS or single file?
  },
  define: {
    'process.env': {}
  }
});
