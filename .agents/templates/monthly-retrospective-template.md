# 月度 AI 复盘（<YYYY-MM>）

> 用法：每月初复制本模板，结合 `pnpm ai:metrics` 自动报告与人工观察填写。
> 归档：完成后存 `.agents/plans/retrospectives/<YYYY-MM>.md`（目录已存在）。
> 原则：度量看是否降低返工/提高一致性/减少跨端问题，不以「AI 写了多少代码」为核心。

## 1. 本月 AI 使用概览

> 数据来自 `pnpm ai:metrics`，复制其「概览 / hook 分布」两节。

- 总事件数：
- 阻断（block）数：
- 提醒（warning）数：

## 2. 有效收益

> AI 实际帮助解决的问题、节省的环节（具体到任务/PR）。

-

## 3. 高频违规（来自 ai-metrics TOP10）

> 复制 ai-metrics「高频违规 TOP10」表。

| 规则 | 次数 |
|------|------|
|  |  |

## 4. 主要问题

> AI 产出导致的返工、误判、漏检（附 PR/任务）。

-

## 5. 跨端问题

> H5/mp/App/鸿蒙专项缺陷、平台分支问题、生成文件误改次数。

-

## 6. 规则更新（回流闭环）

> 本月据高频问题更新的 `.agents/skills` / `.agents/workflows` / `.agents/rules`，并确认已 `pnpm check:adapters` 同步。

| 更新文件 | 解决的违规/问题 | 是否已同步两端 |
|----------|----------------|---------------|
|  |  |  |

## 7. 下月改进项

-

## 附：数据生成方式

```bash
pnpm ai:metrics              # 本月
pnpm ai:metrics --month=YYYY-MM   # 指定月
```

数据源 `.agents/metrics/ai-events.log` 由 hooks 脚本自动写入（本地，已 gitignore，不入库）。
