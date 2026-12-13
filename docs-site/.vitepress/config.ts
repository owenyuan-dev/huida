import { defineConfig } from 'vitepress';

export default defineConfig({
  title: 'Huida（慧答）v2',
  description: '单企业私有化 AI 知识库与业务副驾驶（Java 业务治理 + Python 纯 AI 引擎）',
  srcDir: 'src',
  ignoreDeadLinks: false,

  locales: {
    root: {
      label: 'English',
      lang: 'en-US',
      themeConfig: {
        nav: [
          { text: 'Guide', link: '/guide/installation' },
          { text: '中文文档', link: '/zh/' }
        ],
        sidebar: {
          '/guide/': [
            {
              text: 'Getting Started',
              items: [{ text: 'Private Deployment & Quickstart', link: '/guide/installation' }]
            }
          ]
        }
      }
    },
    zh: {
      label: '简体中文',
      lang: 'zh-CN',
      link: '/zh/',
      themeConfig: {
        nav: [
          { text: '架构与安全', link: '/zh/guide/architecture' },
          { text: '私有化部署', link: '/zh/guide/deployment' },
          { text: '嵌入与 CLI', link: '/zh/guide/development' },
          { text: 'API 契约', link: '/zh/api/spec' },
          { text: '双评测报告', link: '/zh/report/audit' }
        ],
        sidebar: {
          '/zh/guide/': [
            {
              text: '快速上手',
              items: [
                { text: '安装与启动', link: '/zh/guide/installation' },
                { text: '私有化容器部署', link: '/zh/guide/deployment' },
                { text: '挂件嵌入与 CLI 灌库', link: '/zh/guide/development' }
              ]
            },
            {
              text: '核心架构与安全',
              items: [
                { text: '双后端架构与安全白皮书', link: '/zh/guide/architecture' },
                { text: '仓库目录结构', link: '/zh/guide/structure' }
              ]
            }
          ],
          '/zh/api/': [
            {
              text: '跨服务契约',
              items: [{ text: 'Java 网关与 Python AI 接口规范', link: '/zh/api/spec' }]
            }
          ],
          '/zh/report/': [
            {
              text: '量化评测',
              items: [{ text: 'RAG 消融与 30 题 Agent 安全评测', link: '/zh/report/audit' }]
            }
          ]
        }
      }
    }
  },

  themeConfig: {
    search: {
      provider: 'local'
    }
  }
});
