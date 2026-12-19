# h5-e2e-ci — Tasks

- [x] 新增 `e2e-ci` job
- [x] 新增 CI KB 种子
- [x] 复用审批批准/驳回种子
- [x] 仅运行无需 LLM 的 E2E
- [x] YAML 与 compose 配置校验

## 验证结果

- [x] GitHub Actions `e2e-ci` 全链路通过（commit `9b05fc4`）
- [x] 浏览器冒烟 6 passed（`E2E_FULL_STACK` 的 Agent HITL 用例按设计跳过）
