# 本地开发与发布手册（模板）

> 目标：新成员 5 分钟跑通本地环境，10 分钟完成一次可验证发布。

## 1. 从模板创建新项目（3 步改名）

1. 全局包前缀 `@<TEMPLATE_SCOPE>/` → `@<APP_SCOPE>/`。
2. 修改 `infra/` 容器名、宿主机端口与卷名，避免与本机其他项目冲突。
3. 重写 `.agents/project/` 的项目事实（overview / structure / testing-env / task-system）。

## 2. 首次启动

```bash
cp .env.example .env
cp .env.test.example .env.test
pnpm install
pnpm infra:up        # 本地关系库 / 缓存
pnpm db:push         # 推 schema
pnpm db:seed         # 幂等种子
pnpm build
pnpm test
```

## 3. 日常开发

| 服务 | 命令 | 端口 | 备注 |
| --- | --- | --- | --- |
| API | `pnpm dev:api` | `<API_PORT>` | `/docs` 查看契约 |
| Web | `pnpm dev:web` | `<WEB_PORT>` | PC + H5 |
| Admin | `pnpm dev:admin` | `<ADMIN_PORT>` | SPA |

浏览器联调统一使用 `http://localhost:<API_PORT>`，确保 Cookie 同站生效。

## 4. 四层测试

- L1/L2：`pnpm lint && pnpm test`
- L3：`pnpm test:e2e`（先安装浏览器驱动，见 `e2e/` 配置）
- L4：`/dev-test verify` 或 `qa-verifier`，按 `.agents/project/testing-env.md` 核验 Console / Network / 双视口

## 5. 生产发布

```bash
cp .env.example .env.prod     # 严禁提交
docker compose --env-file .env.prod -f infra/docker-compose.prod.yml up -d --build
```

- SSE 反代必须关闭缓冲：`proxy_buffering off; proxy_cache off;`
- 数据库变更先 `pnpm db:generate` 生成迁移，人工复核后执行。
- 发布前确认：健康检查、回滚镜像、环境变量与密钥、迁移顺序。
