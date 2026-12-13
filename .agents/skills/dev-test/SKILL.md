---
name: dev-test
description: "测试与验收统一入口：impact 模式扫描 Git Diff 产出高风险测试重点与回归清单；verify 模式执行本地交互式浏览器验收（Console/Network/双视口）。触发词：测试重点、影响面分析、回归清单、浏览器验收、联调验收、页面走查。"
metadata:
  applicable_flavors: "all"
---

# Test（影响面分析与运行态验收）

> 分清确定性回归与交互式验收：写自动化测试委派 `test-writer`，运行态浏览器联调委派 `qa-verifier`。

## 模式路由

| 模式 | 场景 | 必读参考 |
| :--- | :--- | :--- |
| `impact` | 提测/发版前分析改动影响面与回归重点 | `.agents/skills/testing-qa/SKILL.md` |
| `verify` | 开发后真页面交互、Console/Network/双视口验收 | `.agents/skills/testing-qa/references/browser-qa.md` |

## `impact` 模式流程

1. 获取 `git diff --stat <base>...HEAD`（或工作区改动）与受影响模块列表。
2. 识别高风险链路（认证、权限、支付、配额、迁移、共享契约、全局中间件）。
3. 输出分层回归清单：**P0 必测主链路 / P1 边界与异常路径 / P2 兼容性与回归项**，标明建议执行层级（L1/L2/L3/L4）。

## `verify` 模式流程

1. 读 `.agents/project/testing-env.md` 与 `.agents/memory/testing-memory.md`，先确认服务健康与测试数据就绪。
2. 走查主路径 + 至少 1 条异常/空态路径，核验 **Console 0 未捕获报错**、**Network 0 非预期 4xx/5xx**、桌面 `1440x900` + 移动 `390x844` 无布局溢出。
3. 遇真实验证码/2FA/风控立即暂停交人工；验收完成后输出通过项、阻断项与建议固化为 L3 自动化用例的路径。
