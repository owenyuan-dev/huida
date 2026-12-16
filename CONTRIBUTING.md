# Contributing

## 开发环境

```bash
cp .env.example .env
uv sync --python 3.12
pnpm --dir web install
```

## 提交前检查

```bash
uv run ruff check src tests eval mcp_server
uv run pytest -q
mvn -f gateway-java/pom.xml test
pnpm --dir web build
pnpm --dir packages/widget build
pnpm --dir packages/cli build
```

## 约定

- 一个 PR 只解决一个问题，附带复现步骤或测试证据。
- 安全相关改动请在描述中标注影响面与回滚方案。
- 不要提交 `.env`、真实密钥、个人路径或内部业务数据。
