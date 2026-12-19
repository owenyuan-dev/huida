# Repository Documentation Index

> 简体中文: [README.zh-CN.md](./README.zh-CN.md)

The public documentation site is the primary entry point and defaults to English:

- **Docs site (English default)**: https://owenyuan-dev.github.io/huida/
- **Docs site (Chinese)**: https://owenyuan-dev.github.io/huida/zh/

## Document status

| Document | English | Chinese | Notes |
| :--- | :---: | :---: | :--- |
| Docs site (`docs-site/`) | Default | `/zh/` | Architecture, deployment, integration, API, evaluation |
| [Public launch runbook](./public-launch-runbook.md) | ✅ | [zh-CN](./public-launch-runbook.zh-CN.md) | VPS, DNS, secrets, sync, smoke, rollback |
| [Embedded integration guide](./embedded-integration-guide.md) | — | ✅ | Widget, uni-app, WeCom, Douyin, e-commerce channels |
| [Tech stack & architecture](./tech-stack-architecture.md) | — | ✅ | Design rationale and thesis mapping |
| [Project roadmap](./PROJECT-ROADMAP.md) | — | ✅ | Delivery phases and milestones |
| [Open-source benchmark & v2.1 roadmap](./OPENSOURCE-BENCHMARK-AND-V2.1-ROADMAP.md) | ✅ | [zh-CN](./OPENSOURCE-BENCHMARK-AND-V2.1-ROADMAP.zh-CN.md) | OSS comparison, P0/P1 code audit, and v2.1 slices |
| [v2.1 delivery & development plan](./DEVELOPMENT-PLAN.md) | — | ✅ | v2.1 task order, dependencies, acceptance gates, and quarterly hardening |
| [v2.1 release notes](./RELEASE-NOTES-v2.1.0.md) | — | ✅ | Release highlights, upgrade notes, verification evidence, rollback |
| [Open-source release checklist](./OPEN-SOURCE-RELEASE-CHECKLIST.md) | — | ✅ | Template metadata, dead dependencies, sensitive scan results |
| [Operations runbooks](./runbooks/) | — | ✅ | Backup/restore, certificate rotation, provider switch, capacity planning |
| [Notes](./notes/) | — | ✅ | Demo script, SQL/EXPLAIN tuning, Docling/load baselines |

## Language policy

- English is the default for the public docs site and the root `README.md`.
- Chinese documents use the `.zh-CN.md` suffix or the `/zh/` docs-site locale.
- New public-facing documents should ship English first and add a Chinese counterpart when possible.
