import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import { resolve } from 'path';

export default defineConfig({
  resolve: {
    alias: {
      '@huida/sdk': resolve(__dirname, '../sdk/src/index.ts')
    }
  },
  plugins: [
    vue({
      customElement: true
    })
  ],
  build: {
    sourcemap: true,
    minify: 'esbuild',
    lib: {
      entry: resolve(__dirname, 'src/main.ts'),
      name: 'HuidaAiWidget',
      fileName: format => `huida-widget.${format}.js`,
      formats: ['umd']
    },
    rollupOptions: {
      external: []
    },
    cssCodeSplit: false
  },
  define: {
    'process.env': {}
  }
});
