# Platform Rules（通用骨架）

> 平台 / 环境维度红线路由入口。**具体规则由所选 flavor 的同名文件替换本骨架**（flavor 版与本项目同名，安装时覆盖）。
> 最后校准：2026-08-15

## 按 flavor 路由

| 场景 | 读取 |
| --- | --- |
| 多端移动（uni-app flavor） | `.agents/rules/platform-rules.md`（被 uni flavor 版替换：平台分支表 / nativeBridge 收敛 / 多端禁止事项） |
| 管理后台（admin-naive flavor） | `web-platform-rules.md`（单端红线：浏览器 API 隔离 / SPA 路由兼容 / XSS/CSRF）+ `platform-rules-admin.md`（多后台维度，若适用） |

## 通用红线（所有 flavor）

- 平台 / 环境专属 API 不散落在页面、组件、hooks、store、API 中，统一收敛到封装层（uni：`src/utils/nativeBridge/`；admin：`src/utils/web/`），推荐链路 `page → hooks → services → adapter/封装层`。
- 不假设「一个平台能跑，其他平台就能跑」；发布前必须填平台回归矩阵。
- 涉及平台差异的改动，输出必须含 Platform Risks（列出受影响平台）。
- 多项目 / 多品牌构建差异不属于平台维度，统一走 `enhancements/multi-project-config/`（若装）。

## 接入者补充

- [ ] 项目特有的平台红线（按 `.agents/project/platform-differences.md` 的事实沉淀对应禁止事项）。
