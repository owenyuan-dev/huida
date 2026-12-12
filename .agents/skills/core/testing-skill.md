---
applicable_flavors: [<FRAMEWORK>, admin-naive]
---

# Testing Skill

## 1. Skill 目标

本 Skill 用于规范 AI 生成测试计划、测试用例和回归清单。项目当前以 `pnpm lint` 和 `pnpm type-check` 为基础门禁，自动化测试按风险渐进补齐。

## 2. 适用场景

- 新功能验收。
- BugFix 回归。
- 工具函数测试。
- composable 测试。
- 组件测试。
- H5 E2E。
- 小程序 / App / 鸿蒙真机验证。
- PR Review 的 Missing Tests。

### 不适用

- 代码正确性评审与缺陷扫描 → `review-skill.md`
- 门禁与 CI 配置（ESLint / Husky / lint-staged）→ `quality-gates-skill.md`
- 发布检查与回滚验证 → `release-skill.md`

## 3. 测试分层

```text
Unit Test:
工具函数、纯逻辑、格式化、参数构造。

Composable Test:
分页、倒计时、上传状态、表单提交状态。

Component Test:
Props、Emits、loading、empty、error、用户交互。

Page / E2E:
H5 关键链路、登录、下单、支付回跳、分享。

Platform Validation:
微信小程序、App Android、App iOS、鸿蒙、支付宝/抖音小程序。
```

推荐方向：

- Vue / Vite 生态优先 Vitest。
- 组件测试可使用 Vue Test Utils。
- H5 E2E 可使用 Playwright。
- 小程序和 App 核心链路需要平台工具或真机验证。

> 具体落地步骤（依赖、配置、目录、门禁替换）见 §4.1，当前为预备路线、未落地。

## 4. 当前项目基线

提交前至少运行：

```bash
pnpm lint
pnpm type-check
```

项目尚未配置统一 Vitest / Playwright 脚本时，AI 不应声称已执行自动化测试，只能输出建议或补充脚本方案。

### 4.1 Vitest 落地预备步骤（待引入，当前未落地）

> 本节为"未来引入 Vitest"的预备路线，**当前项目未引入测试依赖、未配置 test 脚本、`lint-staged` 仍为占位**。实际引入属高风险变更（新依赖 + 改全员提交门禁），必须走 SDD proposal + 人工复核，不得在普通开发任务中顺手添加。

引入时按以下顺序（仅供参考，非现在执行）：

1. **依赖**（devDependencies）：`vitest`、`@vue/test-utils`、`@vitest/coverage-v8`（如需覆盖率）。Vue3 + Vite 生态优先 Vitest，对齐 `performance-skill.md`「不为小优化引入大依赖」。
2. **脚本**（package.json）：补 `"test": "vitest"`、`"test:run": "vitest run"`、`"test:coverage": "vitest run --coverage"`。
3. **配置**：`vitest.config.ts` 置于根目录，`environment` 按用例选 `jsdom`（组件测试）或 `node`（纯函数）；alias 对齐 `vite.config.ts`。
4. **目录约定**：测试文件与被测文件同目录、同名 `.test.ts`（如 `src/utils/foo.ts` → `src/utils/foo.test.ts`），不新建集中目录，降低映射成本。
5. **起步范围**：从 `src/utils` 纯函数（格式化、参数构造、金额计算）起步，先跑通 1-2 个用例验证管线，再扩到 `src/hooks` 与组件。
6. **门禁替换**（最后一步，影响全员）：把 `lint-staged` 占位 `"echo 祝您身体健康"` 替换为 `pnpm type-check && pnpm lint`；测试通过率达标后再考虑加 `vitest run`。替换必须团队周知。

最小用例参考（引入后可删）：

```ts
// src/utils/foo.test.ts
import { describe, it, expect } from 'vitest';
import { foo } from './foo';

describe('foo', () => {
  it('应返回预期值', () => {
    expect(foo(input)).toBe(expected);
  });
});
```

## 5. 测试计划模板

```md
## Unit Tests

## Component Tests

## Page / Flow Tests

## Platform Validation

## Regression Cases

## Commands

## Manual Verification

## Residual Risk
```

> 完整可复制模板（含真机型号 / 鸿蒙专项 / App 权限 checklist）见 `.agents/templates/test-plan-template.md`。

## 6. 高风险测试要求

以下场景必须有回归清单：

- 登录、认证、权限。
- 支付、订单、退款、钱包、优惠券。
- 上传、定位、分享、消息推送。
- 全局 request、token、storage。
- 全局 store。
- 公共组件。
- `<路由配置源>`、`<应用配置源>`、环境配置。

必须覆盖：

- 成功路径。
- 接口失败。
- 空数据。
- 登录失效。
- 用户取消。
- 重复点击 / 重复请求。
- 平台差异。

## 7. Review Checklist

```text
[ ] 是否说明已执行命令
[ ] 是否区分自动化测试和人工验证
[ ] 是否覆盖 loading / empty / error
[ ] 是否覆盖多端验证
[ ] 是否覆盖高风险失败路径
[ ] 是否有回归清单
[ ] 是否夸大测试结果
```

## 8. 禁止事项

- 禁止声称运行了未实际运行的测试。
- 禁止用“建议测试”替代高风险回归。
- 禁止忽略小程序和 App 真机差异。
- 禁止只测 happy path。

