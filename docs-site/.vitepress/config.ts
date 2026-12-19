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
          { text: 'Architecture', link: '/guide/architecture' },
          { text: 'Deployment', link: '/guide/deployment' },
          { text: 'Embedding & CLI', link: '/guide/development' },
          { text: 'API', link: '/api/spec' },
          { text: 'Evaluation', link: '/report/audit' },
          { text: '中文文档', link: '/zh/' }
        ],
        sidebar: {
          '/guide/': [
            {
              text: 'Getting Started',
              items: [
                { text: 'Private Deployment & Quickstart', link: '/guide/installation' },
                { text: 'Container Deployment', link: '/guide/deployment' },
                { text: 'Public Launch Runbook', link: '/guide/public-launch' }
              ]
            },
            {
              text: 'Architecture & Security',
              items: [
                { text: 'Dual-Backend Architecture', link: '/guide/architecture' },
                { text: 'Repository Structure', link: '/guide/structure' }
              ]
            },
            {
              text: 'Knowledge Base',
              items: [{ text: 'Knowledge Base User Guide', link: '/guide/kb-guide' }]
            },
            {
              text: 'Integration',
              items: [{ text: 'Shadow DOM Widget & CLI', link: '/guide/development' }]
            }
          ],
          '/api/': [
            {
              text: 'API Contract',
              items: [
                { text: 'Cross-Service Spec', link: '/api/spec' },
                { text: 'Knowledge Base API', link: '/api/kb-api' }
              ]
            }
          ],
          '/report/': [
            {
              text: 'Evaluation',
              items: [{ text: 'Quantitative Evaluation & Audit', link: '/report/audit' }]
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
          { text: '公网上线', link: '/zh/guide/public-launch' },
          { text: '嵌入与 CLI', link: '/zh/guide/development' },
          { text: 'API 契约', link: '/zh/api/spec' },
          { text: '知识库 API', link: '/zh/api/kb-api' },
          { text: '双评测报告', link: '/zh/report/audit' }
        ],
        sidebar: {
          '/zh/guide/': [
            {
              text: '快速上手',
              items: [
                { text: '安装与启动', link: '/zh/guide/installation' },
                { text: '私有化容器部署', link: '/zh/guide/deployment' },
                { text: '公网上线 Runbook', link: '/zh/guide/public-launch' },
                { text: '挂件嵌入与 CLI 灌库', link: '/zh/guide/development' }
              ]
            },
            {
              text: '核心架构与安全',
              items: [
                { text: '双后端架构与安全白皮书', link: '/zh/guide/architecture' },
                { text: '仓库目录结构', link: '/zh/guide/structure' }
              ]
            },
            {
              text: '知识库',
              items: [{ text: '知识库功能使用指南', link: '/zh/guide/kb-guide' }]
            }
          ],
          '/zh/api/': [
            {
              text: '跨服务契约',
              items: [
                { text: 'Java 网关与 Python AI 接口规范', link: '/zh/api/spec' },
                { text: '知识库管理 API', link: '/zh/api/kb-api' }
              ]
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
