> ⚠ **接入必读**：本目录是「项目事实源」骨架——文件内含源项目示例（已部分占位化为 `<PLACEHOLDER>`）。接入新项目时**必须按目标项目实际重写**，dev-* 工作流靠读这些文件建立项目上下文。详见模板根 `QUICKSTART.md` 第 2 步「梳理项目内容」。

---

# Project Context Index

> `.agents/project/` 保存项目事实和模块标准，供各 AI 工具在执行 workflow / skill 前快速建立项目上下文。
> Rules 负责红线，Skills 负责执行步骤，本目录负责说明“本项目实际是什么样”。

## 必读顺序

开始任何编码、Review、发布任务前至少读取：

1. `.agents/rules/project-rules.md`
2. `.agents/project/project-overview.md`
3. `.agents/project/folder-structure.md`
4. `.agents/skills/README.md`

按任务范围继续读取：

| 场景 | 项目上下文 | 配套 Rules / Skills |
| --- | --- | --- |
| API / HTTP | `api-standard.md` | `.agents/skills/core/api-skill.md`、`.agents/rules/high-risk-rules.md` |
| <BUSINESS_DOMAINS> / 状态 | `state-standard.md` | `.agents/skills/core/pinia-skill.md`、`.agents/rules/high-risk-rules.md` |
| 页面 / 模块 / 多端 | `folder-structure.md`、`platform-differences.md` | `.agents/skills/core/<FRAMEWORK>-skill.md`、`.agents/rules/platform-rules.md` |
| UI / 组件 | `ui-standard.md` | `.agents/skills/ui-style-skill.md`、`.agents/skills/core/component-skill.md` |
| 发布 / 环境 / 多项目 | `release-standard.md` | `.agents/skills/core/release-skill.md`、`enhancements/multi-project-config/`（若装） |
| 业务命名 / 领域判断 | `business-glossary.md` | 对应 workflow + review/testing skills |

## 文件说明

| 文件 | 作用 |
| --- | --- |
| `project-overview.md` | 项目定位、技术栈、目标平台、核心模块和核心链路 |
| `folder-structure.md` | 目录职责、主包/模块、生成文件源头 |
| `api-standard.md` | <HTTP_LIB>、`src/http`、`src/api`、接口类型边界 |
| `state-standard.md` | Pinia、`src/store`、`<STORE_LAYER>`、状态归属 |
| `ui-standard.md` | <UI_LIB>、<CSS_SOLUTION>、主题、安全区、组件边界 |
| `platform-differences.md` | H5 / 小程序 / App / 鸿蒙差异与平台分支 |
| `release-standard.md` | 多项目构建、环境、发布前检查 |
| `business-glossary.md` | 业务词汇、核心领域名词和风险链路 |

## 维护原则

- 不复制 `docs/guide/` 全文，只沉淀 AI 执行任务时最常用的项目事实。
- 与代码冲突时，以代码为准，并在输出中标记需要修正文档。
- 新增 project 文档前先确认是否已有 Rules / Skills / guide 承担，避免重复事实源。
