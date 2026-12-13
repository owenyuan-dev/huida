# 环境变量模板（.env.example）

> 提交到仓库的只有示例值；真实密钥、域名、账号一律放本地 `.env*` 并加入 `.gitignore`。

```dotenv
NODE_ENV=development

# 服务
API_HOST=127.0.0.1
API_PORT=<API_PORT>
WEB_ORIGIN="http://localhost:<WEB_PORT>"
ADMIN_ORIGIN="http://localhost:<ADMIN_PORT>"

# 数据库 / 缓存
DATABASE_URL="<DATABASE_URL>"
REDIS_URL="<REDIS_URL>"

# 认证（仅本地开发示例值，生产必须替换为 32+ 字符随机值）
JWT_ACCESS_SECRET="dev_only_replace_me"
JWT_REFRESH_SECRET="dev_only_replace_me"
JWT_ACCESS_TTL_SECONDS=900
JWT_REFRESH_TTL_SECONDS=604800

# 存储（local | s3）
STORAGE_DRIVER=local
STORAGE_LOCAL_DIR=.uploads
S3_ENDPOINT=""
S3_REGION=""
S3_BUCKET=""
S3_ACCESS_KEY_ID=""
S3_SECRET_ACCESS_KEY=""

# AI（按需开启）
LLM_BASE_URL="<LLM_BASE_URL>"
LLM_API_KEY=""
LLM_PRIMARY_MODEL="<PRIMARY_MODEL>"
LLM_FALLBACK_MODEL="<FALLBACK_MODEL>"
LLM_TIMEOUT_MS=25000

# 支付（按需开启）
PAYMENT_PROVIDER_KEY=""
PAYMENT_WEBHOOK_SECRET=""
```

## 命名与安全约定

- 变量按「服务 / 数据库 / 认证 / 存储 / AI / 支付」分组，新增变量必须同步 `.env.test.example`。
- `.env`、`.env.*`（除 `*.example`）全部 gitignore；CI 用仓库 Secrets 注入。
- 测试环境使用独立数据库与缓存，禁止指向生产。
- 任何日志、错误响应、任务评论都不得输出密钥或完整连接串。
