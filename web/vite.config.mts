import type { UserConfig, ConfigEnv } from 'vite';
import { loadEnv } from 'vite';
import { resolve } from 'path';
import { wrapperEnv } from './build/utils';
import { createVitePlugins } from './build/vite/plugin';
import { OUTPUT_DIR } from './build/constant';
import { createProxy } from './build/vite/proxy';
import pkg from './package.json';
import { format } from 'date-fns';
const { dependencies, devDependencies, name, version } = pkg;

const __APP_INFO__ = {
  pkg: { dependencies, devDependencies, name, version },
  lastBuildTime: format(new Date(), 'yyyy-MM-dd HH:mm:ss'),
};

function pathResolve(dir: string) {
  return resolve(process.cwd(), '.', dir);
}

export default ({ command, mode }: ConfigEnv): UserConfig => {
  const root = process.cwd();
  const env = loadEnv(mode, root);
  const viteEnv = wrapperEnv(env);
  // 为缺失的自定义 .env 提供可运行的安全默认值；仓库内 .env.* 为演示默认配置
  viteEnv.VITE_PORT = viteEnv.VITE_PORT || 5173;
  viteEnv.VITE_PUBLIC_PATH = viteEnv.VITE_PUBLIC_PATH || '/';
  viteEnv.VITE_GLOB_APP_TITLE = viteEnv.VITE_GLOB_APP_TITLE || 'Huida（慧答）';
  viteEnv.VITE_GLOB_APP_SHORT_NAME = viteEnv.VITE_GLOB_APP_SHORT_NAME || 'huida';
  viteEnv.VITE_USE_MOCK = viteEnv.VITE_USE_MOCK || 'false';
  viteEnv.VITE_LOGGER_MOCK = viteEnv.VITE_LOGGER_MOCK ?? false;
  viteEnv.VITE_PROXY = viteEnv.VITE_PROXY || [];
  viteEnv.VITE_GLOB_API_URL = viteEnv.VITE_GLOB_API_URL || '/rag-api';
  viteEnv.VITE_GLOB_API_URL_PREFIX = viteEnv.VITE_GLOB_API_URL_PREFIX || '';
  viteEnv.VITE_GLOB_FILE_URL = viteEnv.VITE_GLOB_FILE_URL || '';
  viteEnv.VITE_GLOB_UPLOAD_URL = viteEnv.VITE_GLOB_UPLOAD_URL || '/rag-api/api/v1/documents/upload';
  viteEnv.VITE_BUILD_COMPRESS = viteEnv.VITE_BUILD_COMPRESS || 'none';
  viteEnv.VITE_BUILD_COMPRESS_DELETE_ORIGIN_FILE = viteEnv.VITE_BUILD_COMPRESS_DELETE_ORIGIN_FILE ?? false;
  const { VITE_PUBLIC_PATH, VITE_PORT, VITE_PROXY } = viteEnv;
  const isBuild = command === 'build';
  return {
    base: VITE_PUBLIC_PATH || '/',
    esbuild: {},
    resolve: {
      alias: [
        {
          find: /\/#\//,
          replacement: pathResolve('types') + '/',
        },
        {
          find: '@',
          replacement: pathResolve('src') + '/',
        },
      ],
      dedupe: ['vue'],
    },
    plugins: createVitePlugins(viteEnv, isBuild),
    define: {
      __APP_ENV__: JSON.stringify(env.APP_ENV),
      __APP_INFO__: JSON.stringify(__APP_INFO__),
      __VUE_PROD_HYDRATION_MISMATCH_DETAILS__: false,
    },
    server: {
      host: true,
      port: VITE_PORT || 8001,
      proxy: createProxy(VITE_PROXY),
    },
    optimizeDeps: {
      include: [],
    },
    build: {
      target: 'es2020',
      cssTarget: 'chrome80',
      outDir: OUTPUT_DIR,
      reportCompressedSize: false,
      chunkSizeWarningLimit: 2000,
      // 构建分包策略
      rollupOptions: {
        treeshake: {
          // mock 目录下的文件都是「导出值被显式消费」的纯数据模块，标记无副作用后
          // 使用方把 VITE_USE_MOCK 改成 false 时能被完整摇掉（faker + mockjs 约 0.5MB）。
          // 默认构建 mock 是开着的，此配置不参与裁剪；这里只对项目自身的 mock/ 目录生效，
          // 避免误伤 node_modules 里路径同样含 mock 的包（如 @alova/mock）。
          moduleSideEffects: (id) =>
            id.includes('node_modules') ? true : !/[\\/]mock[\\/]/.test(id),
        },
        output: {
          // 只固定「几乎不会变」的第三方基座，便于长期缓存；
          // naive-ui / 业务模块交给 rollup 按路由入口自然分割，
          // 避免整库被提前拉进首屏（此前 naive-ui 单块 1MB 且被入口同步引用）。
          manualChunks(id) {
            if (!id.includes('node_modules')) return;
            if (id.includes('/node_modules/vue/') || id.includes('/node_modules/@vue/')) {
              return 'vue';
            }
            if (id.includes('/node_modules/vue-router/')) return 'vue-router';
            if (id.includes('/node_modules/pinia/')) return 'pinia';
            if (id.includes('/node_modules/@vueuse/')) return 'vueuse';
            if (id.includes('/node_modules/lodash-es/')) return 'lodash-es';
            if (id.includes('/node_modules/@vicons/')) return 'vicons';
            // 以下均为体积大、且只被个别路由使用的库，单独成块后仍保持按需加载
            if (id.includes('/node_modules/echarts/') || id.includes('/node_modules/zrender/')) {
              return 'echarts';
            }
            if (
              id.includes('/node_modules/vuedraggable/') ||
              id.includes('/node_modules/sortablejs/')
            ) {
              return 'vuedraggable';
            }
            if (id.includes('/node_modules/@vueup/') || id.includes('/node_modules/quill/')) {
              return 'vue-quill';
            }
          },
        },
      },
    },
  };
};
