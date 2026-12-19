# h5-e2e-ci — Tasks

- [x] 新增 `e2e-ci` job
- [x] 新增 CI KB 种子
- [x] 复用审批批准/驳回种子
- [x] 仅运行无需 LLM 的 E2E
- [x] YAML 与 compose 配置校验

## 验证结果

- [x] GitHub Actions `e2e-ci` 全链路通过（commit `9b05fc4`）
- [x] 浏览器冒烟 6 passed（`E2E_FULL_STACK` 的 Agent HITL 用例按设计跳过）

## 业务页覆盖扩展（2026-12-19）

- [x] `ci-kb.sql` 增加已完成文档、父子切片与线索种子（幂等）
- [x] `e2e/knowledge.spec.ts`：列表、切片预览、上传去重、搜索与删除
- [x] `e2e/leads.spec.ts`：线索展示、状态更新、刷新持久化
- [x] `e2e/eval.spec.ts`：模型栈、消融表格与统计
- [x] `rag.ts` 线索列表/状态更新改走网关 BFF（不再依赖浏览器 Admin Key）
- [x] 本地容器内 Chromium 实跑 5 passed；`vue-tsc --noEmit` 通过
