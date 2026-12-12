/*
 * @Date: 2025-12-19 10:48:17
 * @LastEditors: yosan
 * @LastEditTime: 2025-12-22 10:07:38
 * @FilePath: /huida-service/packages/docs/.vitepress/config.ts
 */
import { defineConfig } from 'vitepress';

export default defineConfig({
  title: 'Huida Service',
  description: 'A powerful, open-source RAG knowledge base system',
  srcDir: 'src',

  locales: {
    root: {
      label: 'English',
      lang: 'en',
      themeConfig: {
        nav: [
          { text: 'Guide', link: '/guide/installation' },
          { text: 'API', link: '/api/spec' }
        ],
        sidebar: {
          '/guide/': [
            {
              text: 'Guide',
              items: [
                { text: 'Installation', link: '/guide/installation' }
                // Add more items as they are translated
              ]
            }
          ]
        }
      }
    },
    zh: {
      label: '简体中文',
      lang: 'zh',
      link: '/zh/',
      themeConfig: {
        nav: [
          { text: '指南', link: '/zh/guide/installation' },
          { text: 'API', link: '/zh/api/spec' },
          { text: '审计报告', link: '/zh/report/audit' }
        ],
        sidebar: {
          '/zh/guide/': [
            {
              text: '基础指南',
              items: [
                { text: '安装', link: '/zh/guide/installation' },
                { text: '快速开始', link: '/zh/guide/development' },
                { text: '部署', link: '/zh/guide/deployment' }
              ]
            },
            {
              text: '核心架构',
              items: [
                { text: '架构设计', link: '/zh/guide/architecture' },
                { text: '项目结构', link: '/zh/guide/structure' }
              ]
            }
          ],
          '/zh/api/': [
            {
              text: 'API 文档',
              items: [{ text: '接口规范', link: '/zh/api/spec' }]
            }
          ],
          '/zh/report/': [
            {
              text: '项目报告',
              items: [{ text: '审计报告', link: '/zh/report/audit' }]
            }
          ]
        }
      }
    }
  },

  themeConfig: {
    socialLinks: [{ icon: 'github', link: 'https://github.com/your-repo/huida-service' }],

    search: {
      provider: 'local'
    }
  }
});
