# `.agents/changes/` — 轻量 Spec 变更目录

> 借鉴 OpenSpec / Spec Kit 轻量化实践：只对 **>3 文件 / 跨模块 / 高风险** 任务按需创建变更目录，小改动无需建单。

## 目录约定

```text
.agents/changes/
├── <slug>/                 # 进行中的变更（如 auth-token-rotation）
│   ├── proposal.md         # 背景、目标、Explicit No-Go、方案与风险
│   └── tasks.md            # 可勾选微任务、验收标准与验证命令
└── archive/
    └── YYYY-MM-DD_<slug>/  # 交付完成后归档，并将非平凡经验沉淀至 .agents/memory/
```

## 生命周期

1. **立项（`dev-discover` / `dev-development`）**：创建 `<slug>/proposal.md` 与 `tasks.md`，确认后再动代码。
2. **执行与交接**：每完成一项勾选 `tasks.md`；跨会话续做时直接以 `tasks.md` 为唯一进度事实源。
3. **收尾归档**：合入主干后移入 `archive/YYYY-MM-DD_<slug>/`，把可复用的根因与约束提炼进 `.agents/memory/MEMORY.md`。
