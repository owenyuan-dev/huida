# 安装与本地开发启动

## 环境要求

- **Python**: 3.12+（推荐使用 `uv`）
- **Java**: JDK 17 或 21 + Maven 3.9+
- **Node.js**: 20+ / 22+ + pnpm 12+
- **容器**: Docker & Docker Compose v2

## 1. 启动基础设施（ParadeDB + Redis）

```bash
cp .env.example .env
docker compose up -d paradedb redis
```

## 2. 启动 Java 业务治理网关（:8090）

```bash
mvn -f gateway-java/pom.xml spring-boot:run
```

## 3. 启动 Python 纯 AI 引擎（:8000）

```bash
uv sync --python 3.12 --python-preference only-managed
uv run uvicorn huida.api.main:app --reload --port 8000
```

## 4. 启动 Vue 3 前端工作台（:8001）

```bash
pnpm --dir web install
pnpm --dir web dev
```

打开 `http://127.0.0.1:8001`（Docker 部署入口为 `http://127.0.0.1:8088`），可在「企业智能副驾驶」页面通过演示账号切换 `admin` / `ops_manager` / `rd_user` / `staff` 体验分级密级检索与大额退款审批闭环。
