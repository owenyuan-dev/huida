# Jira 操作细节（jira-workflow 集成）

> 用途：`dev-delivery-lifecycle` 各 Phase 涉及的 Jira 操作落地细节。通道约定 / 凭据 / 命令速查的**权威真源是 `.agents/workflows/jira-ops.md`**，本文件只补充 lifecycle 场景化的用法与旧通道（存量兼容）说明。
> 2026-08-15 随 v1.6.0 双轨收敛从 SKILL.md 下沉。

---

## 1. 通道总览（详见 jira-ops.md §1）

| 操作 | 首选 | 降级 |
|------|------|------|
| 查需求/子任务（Phase 1.2 / Phase 4 门禁） | MCP `mcp__jira-workflow__issue_info(key="SAAS-XXXX")` | CLI `python -m jira_workflow issue-info SAAS-XXXX` |
| 建子任务（Phase 3.2 通道 A） | CLI `jira_workflow create`（0.5~8h 校验、必填预估） | — |
| 建子任务（Phase 3.2 通道 B，存量） | `scripts/create_delivery_tasks.py` 批量 | — |
| 状态流转 / 提测（Phase 6.2.1） | `/dev-jira-submit-test`（见 jira-ops.md §3.1） | — |

凭据：jira-workflow 走 `~/.jira-workflow/`（配置见工具仓库 `docs/team-setup.md`）；通道 B 走本项目 `env/.jira.local`（`*.local` 已被 Git 忽略）。

## 2. Phase 4 编码前置门禁（无子任务禁止编码）

主路径（SKILL.md 已列）：

```bash
# MCP: mcp__jira-workflow__issue_info(key="SAAS-XXXX") → fields.subtasks
# CLI: python -m jira_workflow issue-info SAAS-XXXX
```

判断逻辑：subtasks 为空 → 「⛔ 无子任务，请先执行 Phase 3 创建子任务后再编码」；非空 → 列出 key + summary 记录备用。

### 降级：jira-workflow 不可用时的 PowerShell 直调（旧写法，仅排障用）

```powershell
# 凭据来自 env/.jira.local（旧通道），先加载到环境变量
Get-Content env/.jira.local | ForEach-Object {
    if ($_ -match '^\s*([^#=]+)=(.+)$') {
        Set-Item -Path "env:$($matches[1].Trim())" -Value $matches[2].Trim()
    }
}
$h=@{Authorization="Bearer $env:JIRA_TOKEN"}
$r=Invoke-RestMethod -Uri "$env:JIRA_BASE_URL/rest/api/2/issue/SAAS-XXXX?fields=subtasks,summary" -Headers $h
if ($r.fields.subtasks.Count -eq 0) {
  Write-Output "⛔ 无子任务，请先执行 Phase 3 创建子任务后再编码"
} else {
  Write-Output "✅ 已有 $($r.fields.subtasks.Count) 个子任务："
  $r.fields.subtasks | ForEach-Object { Write-Output "  $($_.key) | $($_.fields.summary)" }
}
```

> 项目元数据（Issue 类型 ID 等）可用 `scripts/check_jira_meta.py` 查询（自动读取 env/.jira.local）。

## 3. Phase 3.2 通道 B：批量建单脚本（存量兼容）

```bash
python .agents/skills/dev-delivery-lifecycle/scripts/create_delivery_tasks.py \
  --parent SAAS-XXXX \
  --tasks local/SAAS-XXXX_tasks.json \
  --token $JIRA_TOKEN \
  --base-url $JIRA_BASE_URL
```

- 任务配置 JSON（`local/SAAS-XXXX_tasks.json`）与交付报告（`local/delivery_report_SAAS-XXXX_YYYYMMDD_HHMMSS.md`）统一输出到项目根 `local/` 目录（`.gitignore` 已配 `/local/`），目录不存在时自动创建。
- 建单结果核对：`issue-info` 或 Jira 网页端确认子任务数量/工时/经办人；如脚本因网络超时误报失败但实际建单成功，删除重复任务用 `DELETE /rest/api/2/issue/{key}`（详见 `../dev-requirement-breakdown/SKILL.md` 注意事项）。

## 4. 与 jira-ops 的边界（不重复走两套）

- **拆分方法论**（怎么拆、估多少）→ 本技能 Phase 3.1 + `estimation_standards.md`（真源在 `dev-requirement-breakdown/references/`）
- **建单执行** → 通道 A（`jira_workflow create`，默认）或通道 B（批量脚本），二选一
- **状态流转 / 提测** → `jira-ops.md` §3（`/dev-jira-task` / `/dev-jira-submit-test`），本技能不直改 Jira 状态（Phase 3 建单除外）
