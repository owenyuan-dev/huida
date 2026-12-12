# `.agents/templates/pr-template.md`

> Pull Request / Merge Request 描述模板。字段与 `.agents/skills/core/git-mr-skill.md` 第 5 节、`.agents/skills/core/review-skill.md` 对齐，可被 Codex / Claude / Trae adapter 直接引用。
> 复制后替换 `<>` 占位符；不要硬编码版本号、负责人、环境地址。

---

## 背景 / 动因

<!-- 本次改动的需求来源、PRD/Issue 链接、解决什么问题。一句话说明为什么做。 -->

<背景说明>

关联需求：<PRD / Issue / 任务链接>

## 改动内容

<!-- 列出主要改动点，按模块/功能分组。 -->

- <改动点 1>
- <改动点 2>

## 影响范围

<!-- 哪些模块、模块、页面、接口、<BUSINESS_DOMAINS> 受影响；是否涉及公共组件/全局逻辑。 -->

- 模块：<src/api | src/store | src/<MODULES>/* | src/components | ...>
- 链路：<登录 | 支付 | 订单 | 直播 | IM | ...>
- 公共影响：<是 / 否，若是说明哪些页面被波及>

## 多端验证

<!-- 必须明确勾选本次涉及并验证过的平台；未涉及的平台注明「不涉及」。 -->

- [ ] H5
- [ ] 微信小程序（mp-weixin）
- [ ] App Android
- [ ] App iOS
- [ ] 鸿蒙（app-harmony）
- [ ] 支付宝小程序（mp-alipay）
- [ ] 抖音小程序（mp-toutiao）

## 自测 / 测试情况

<!-- 项目当前无独立测试框架，至少跑通 lint + type-check + 关键路径手测。 -->

- [ ] `pnpm lint` 通过
- [ ] `pnpm type-check` 通过
- [ ] 关键路径手测通过（注明路径）
- [ ] 回归路径：<列出需回归的关联页面/链路>

## 风险点

<!-- 标注 High Risk 与否；高风险链路必须说明人工复核重点。 -->

- 是否 High Risk：<是 / 否>
- 风险说明：<兼容性 / 性能 / 状态/生命周期 / 数据正确性 / ...>
- 高风险链路（登录/支付/订单/钱包/优惠券/权限/全局 request/store）是否触及：<是 / 否，若是注明>

## 回滚方案

<!-- 出问题时如何回滚：回退 commit / 配置开关 / 灰度策略。 -->

<回滚方式>

## AI 使用说明

<!-- 必须如实填写 AI 参与情况，不隐藏 AI 介入。 -->

- 是否使用 AI：<是 / 否>
- 使用场景：<需求分析 / 编码 / 测试用例 / Review / 文档 / ...>
- 人工确认内容：<列出人工复核并确认的部分>
- 引用 workflow：<.agents/workflows/xxx.md，若使用>

## 人工确认（Reviewer 填写）

<!-- Reviewer 复核结论。 -->

- [ ] 高风险链路已人工复核
- [ ] 多端影响已评估
- [ ] 测试与回归说明充分
- 结论：<Approve / Comment / Request Changes>
