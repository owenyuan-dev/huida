---
name: contract-sync-skill
description: "后端契约资产同步与消费：接口联调找端点/核对字段/查枚举与状态字典/确认契约变更/同步前端 TS 契约副本时使用。真源 = 后端契约仓 docs/api（catalog + detail/contract.d.ts + ts/{enums,literals}.ts），同步副本锚定 tag 并由 MANIFEST 记录。触发词：接口对接、字段核对、状态码含义、后端接口变更、契约缺口、同步契约、check:contract。"
metadata:
  applicable_flavors: "fullstack,react-nextjs,admin-naive,uni-app"
---

# 契约同步与消费（实战版 · 多端双档）

> 来自生产项目的契约治理沉淀。原则：**单一真源 + 锚定版本 + 生成物禁手改 + fail loud**。
> 多端形态下各端有独立配置档，但真源、命令与纪律一致；同文改动须多档同步提交。

## §1 真源三层（按需直读后端仓）

- **端点索引**：`docs/api/catalog/api-<端>.md`（含 Controller#方法 与源码行号）。
  ⚠️ catalog 有漏报史；端点存在性判据以 **源码 ∪ 部署 OAS** 为准，只认 catalog 会把已交付端点误判成缺口。
- **字段契约**：`docs/api/detail/api-<端>/<域>/contract.d.ts`（namespace + JSDoc，按域维护；语义层在 `detail.md`，不落副本）。
- **字典**：`docs/api/ts/enums.ts`（枚举族）+ `ts/literals.ts`（无 enum 的业务状态）。
  **禁 hardcode 的供给面 = 二者之并**。

## §2 命令与锚定

```bash
# 配置：scripts/contract-sync.manifest.json（backendRepo / anchor / files.src→dest）
pnpm sync:contract       # 同步：git show <ref>:<src> 生成副本 + 写 MANIFEST（缺省锚 = 最新 contract-* tag）
pnpm check:contract:sync # 重放比对：按 MANIFEST 锚重新生成 → 逐字节比对，漂移 exit 1
pnpm sync:contract -- --ref <tag|sha>          # 显式钉版本
pnpm check:contract:sync -- --soft            # 无后端仓时仅校验副本 sha256 完整性
pnpm check:contract      # 枚举/字典四态 diff（contract-check.manifest.json）
pnpm check:contract -- --scope <side>
```

> 可执行脚本：`scripts/contract-sync.mjs`（同步/重放）、`scripts/contract-check.mjs`（四态 diff）。解析 / git 失败 exit 2，漂移 exit 1，不静默跳过。

- 读取走 `git show <ref>:<path>`——**不要求后端工作区检出对应分支**，只需本地仓已 fetch。
- 锚点看 `MANIFEST.json`（backend ref/commit/branch/commitDate + 逐文件 sha256），回答「对齐哪个后端版本」以它为准。
- 后端有新 `contract-*` tag 时 `--check` 输出提示（落后是提示不是漂移）。
- 无后端仓时降级为 MANIFEST sha256 完整性校验（`--soft`），不静默跳过。

## §3 消费形态与收敛纪律

- `contract.d.ts` 是 **ambient 全局命名空间**（0 export）→ 直接写类型名，**不 import**。
- 字典（`enums` / `literals`）是 ESM 模块 → 按本端落点 import。
- 存量手写 typings 迁移节奏：**按域「先别名、后整行」**（`export type X = Api.<端>.<域>.X`）。
- ⚠ **字段一致也不能盲目 alias**：字段名全同也可能值域精度不同（前端精确 union vs 后端 `| string` 兜底），alias 会丢值域且 switch 穷尽失效。正确姿势：
  1. 新代码直接用契约类型；
  2. 存量手写保留（更精确时）；
  3. 不符只改那一个字段；
  4. 唯一可整行 alias 情形 = 值域真子集且无额外精度损失。

## §4 wire 三红线（后端序列化 ↔ 契约 ↔ 前端类型）

- Long / long → **string**（分页 total/current/size 等经显式序列化器转 number 的例外需在契约标注）。
- Integer / BigDecimal → **number**（金额单位统一约定，如「分」）。
- 时间双形态（框架序列化格式 vs 手写 toString 的 ISO）**同端点可混用**，联调以实测为准。

## §5 变更面确认

- 后端契约变更以后端 MR diff 为准（MR 必含 catalog / ts / contract.d.ts diff）。
- 契约缺口（后端无对应端点/字段）：走缺口台账登记，**不在前端补假类型硬凑**。
- 改动命中契约层时，测试档位不可降级（见 `.agents/skills/testing-qa/SKILL.md` 的不可降级例外）。

## §6 四态 diff 与硬门禁

枚举/字典核对产出四态：

| 态 | 判据 | 处理 |
| :--- | :--- | :--- |
| 一致 | 契约值域 == 实现值域 | 通过 |
| 出入 | 实现有·契约无（前端造了后端没有的值）或契约有·实现无 | **fail loud，exit 1** |
| 子集视图 | 契约 ⊃ 实现且 `subsetAllowed` | 仅警告（跨端字典允许子集） |
| 已知分歧 | `knownDivergence` | 照实打印不阻断，裁定后删标记 |

解析失败一律 exit 2，**禁止静默跳过**。

## §7 约束

- 契约副本**禁手改**（重放比对 + MANIFEST sha256 双拦）；改字段/加状态 → 去后端真源改 → 重跑 sync。
- 同步器的上游格式修补（幂等空转 + 计数告警）：修补统计骤增 = 后端格式变了，先复核再升级规则。
- `catalog/*.md` / `detail.md` 不落前端副本（体积大、消费频次低，直读后端仓）。
- 生成物手改被 hooks / CI 硬阻断（生成物清单见 `.agents/project/conventions.md`）。
