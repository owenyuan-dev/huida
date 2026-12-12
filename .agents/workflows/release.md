# `.agents/workflows/release.md`

# Release Workflow

## 1. 目标

用于发布前检查、版本说明、Changelog、回滚方案和多端发布风险确认。AI 只能辅助检查和生成说明，不能替代发布负责人决策。

## 2. 适用场景

- H5 发布。
- 微信小程序发布。
- App Android / iOS 发布。
- 鸿蒙发布。
- 多项目构建发布。
- 热修复、灰度、回滚。

## 3. 输入材料

- 版本号。
- 发布项目：saas / zhuiban / yangwei / 其他。
- 发布平台。
- 合并 PR 或提交范围。
- 测试报告。
- 已知问题。
- 回滚方案。

## 4. 标准流程

```text
确认发布范围
↓
检查分支和提交
↓
检查项目配置和环境
↓
检查 <路由配置源> / <应用配置源> 生成影响
↓
检查权限、AppID、域名、包体和平台差异
↓
生成 Changelog / Release Note
↓
生成回滚方案和发布后验证清单
↓
上线前审查 gate（分端/分平台 Go / Hold / No-Go / Kill，见 §5.3）
↓
gate 判 Go 后生产合并（git-release-merge-skill）
```

## 5. 必须检查

### 5.1 强制约束（技术栈对齐）

- 请求层 <HTTP_LIB>（`<HTTP_LAYER>` + `src/api/*.ts`）、状态 `src/store/`（<STORE_LAYER>）、主包 + 模块（7 个，单一事实源 `config/sub-packages.ts`）、多项目 `config/projects/{saas,qianyueji}/`。
- **禁止**通用 VAF 残留：`src/composables`、`src/stores`、自封装 `request.ts`、页面直写 `原生请求`。
- **不手改生成文件**：含 `src/<路由配置>`、`src/<应用配置>`、`config/registry.autogen.ts`、schema 覆盖页等，完整清单见 `.agents/rules/generated-files-rules.md`。
- 发布涉及登录/支付/订单/钱包/优惠券/权限/全局 request/store/App 权限/小程序配置/发布脚本时，标记 High Risk + 人工复核（见 `.agents/rules/high-risk-rules.md`）。

### 5.2 配置与生成文件检查

- `config/projects/*.ts` 是否符合目标项目。
- `env/.env.project` 是否为生成缓存，不作为唯一依据。
- `<路由配置源>` 与生成的 `src/<路由配置>` 是否同步。
- `<应用配置源>` 与生成的 `src/<应用配置>` 是否同步。
- App 权限、隐私协议、微信 SDK、支付参数是否变化。
- 小程序合法域名、模块体积、审核风险。

### 5.3 上线前审查 gate（pre-release-review）

- 按 `.agents/skills/core/pre-release-review-skill.md` 7 步执行：Bug 回归 / 发布就绪清单 / 端就绪矩阵（多端项目四端分别、admin 项目双平台×多项目×环境组合）/ 版本与环境配置核查 / 风险终评 / 回滚预案 / 分端（分平台）判定。
- **Go / Conditional Go** 才可发布；**No-Go / Kill** 禁止发布（Kill 回炉）。
- 生产合并操作见 `.agents/skills/core/git-release-merge-skill.md`（release 分支 → 生产分支）。
- H5 静态资源路径、登录回跳、支付回跳。
- 发布后核心链路验证：打开、登录、接口、订单、支付、分享、埋点。
- Aegis 初始化、用户标识、API 错误上报是否符合目标环境。
- track / eventBatch 埋点 endpoint、弱网重试、失败降级是否正常（埋点统一在 `src/services/track/`，原 `cls/` 已迁移）。
- 埋点和错误日志是否完成敏感信息脱敏，不上报 token、手机号等隐私数据。

## 6. 输出格式

```md
## Release Scope

## Config Checks

## Platform Checks

## Changelog

## Release Note

## Rollback Plan

## Post-release Verification

## Human Approval Required
```

> `## Changelog` 详细分类（Features / Breaking Changes / Platform Notes 等）见 `.agents/templates/changelog-template.md`；`## Release Note` 完整字段（版本信息 / 配置检查 / 回滚 / 发布后验证）见 `.agents/templates/release-note-template.md`。

## 7. Definition of Done

- 发布范围明确。
- 构建命令明确。
- 环境和配置检查完整。
- 回滚方案存在。
- 高风险链路有人工确认。

