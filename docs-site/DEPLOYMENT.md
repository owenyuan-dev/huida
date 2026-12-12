# 部署与运维指南

本指南提供汇答服务（Huida Service）的完整部署和运维说明。

## 目录

- [系统要求](#系统要求)
- [本地开发](#本地开发)
- [生产部署](#生产部署)
  - [Docker 部署](#docker-部署)
  - [Kubernetes 部署](#kubernetes-部署)
  - [传统服务器部署](#传统服务器部署)
- [环境配置](#环境配置)
- [数据库管理](#数据库管理)
- [监控与日志](#监控与日志)
- [备份与恢复](#备份与恢复)
- [故障排查](#故障排查)

---

## 系统要求

### 硬件要求

| 资源 | 最低配置 | 推荐配置 |
|------|----------|----------|
| CPU | 2 核 | 4 核+ |
| 内存 | 4 GB | 8 GB+ |
| 存储 | 20 GB | 50 GB+ SSD |
| 网络 | 10 Mbps | 100 Mbps+ |

### 软件要求

| 组件 | 版本要求 |
|------|----------|
| Node.js | >= 20.19.0 |
| pnpm | >= 10.5.0 |
| PostgreSQL | >= 14 |
| Redis | >= 6 (可选，用于缓存) |
| Docker | >= 20.10 (使用 Docker 部署) |
| Docker Compose | >= 2.0 (使用 Docker 部署) |

---

## 本地开发

### 1. 克隆项目

```bash
git clone https://github.com/your-org/huida-service.git
cd huida-service
```

### 2. 安装依赖

```bash
pnpm install
```

### 3. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，配置必要的环境变量
```

### 4. 初始化数据库

```bash
# 生成 Prisma Client
pnpm --filter @huida/core prisma generate

# 运行数据库迁移
pnpm --filter @huida/core prisma migrate deploy

# (可选) 填充种子数据
pnpm --filter @huida/core prisma db seed
```

### 5. 启动开发服务器

```bash
# 启动所有服务
pnpm dev

# 或者单独启动
pnpm --filter @huida/backend-open dev    # 后端 API
pnpm --filter @huida/admin-console dev   # 管理后台
pnpm --filter @huida/frontend-widget dev # 前端组件
```

### 6. 访问应用

- 后端 API: http://localhost:3000
- 管理后台: http://localhost:5173
- API 文档: http://localhost:3000/documentation

---

## 生产部署

### Docker 部署（推荐）

#### 1. 创建生产环境配置

```bash
cp .env.example .env.production
# 编辑 .env.production 配置生产环境变量
```

#### 2. 使用 Docker Compose 部署

创建 `docker-compose.yml`:

```yaml
version: '3.8'

services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: huida
      POSTGRES_USER: huida
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U huida"]
      interval: 10s
      timeout: 5s
      retries: 5

  backend:
    build:
      context: .
      dockerfile: Dockerfile.backend
    environment:
      DATABASE_URL: postgresql://huida:${DB_PASSWORD}@postgres:5432/huida
      OPENAI_API_KEY: ${OPENAI_API_KEY}
      OPENAI_BASE_URL: ${OPENAI_BASE_URL}
      JWT_SECRET: ${JWT_SECRET}
      NODE_ENV: production
    depends_on:
      postgres:
        condition: service_healthy
    ports:
      - "3000:3000"
    restart: unless-stopped

  admin:
    build:
      context: .
      dockerfile: Dockerfile.admin
    environment:
      VITE_API_BASE_URL: https://api.your-domain.com
    ports:
      - "80:80"
    depends_on:
      - backend
    restart: unless-stopped

volumes:
  postgres_data:
```

#### 3. 启动服务

```bash
docker-compose up -d
```

---

### Kubernetes 部署

#### 1. 创建 ConfigMap

```yaml
# configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: huida-config
data:
  NODE_ENV: "production"
  DATABASE_URL: "postgresql://huida:PASSWORD@postgres:5432/huida"
```

#### 2. 创建 Secret

```yaml
# secret.yaml
apiVersion: v1
kind: Secret
metadata:
  name: huida-secret
type: Opaque
stringData:
  OPENAI_API_KEY: "your-api-key"
  JWT_SECRET: "your-jwt-secret"
  DB_PASSWORD: "your-db-password"
```

#### 3. 部署后端

```yaml
# backend-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: huida-backend
spec:
  replicas: 3
  selector:
    matchLabels:
      app: huida-backend
  template:
    metadata:
      labels:
        app: huida-backend
    spec:
      containers:
      - name: backend
        image: your-registry/huida-backend:latest
        ports:
        - containerPort: 3000
        envFrom:
        - configMapRef:
            name: huida-config
        - secretRef:
            name: huida-secret
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "1Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 3000
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 3000
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: huida-backend-service
spec:
  selector:
    app: huida-backend
  ports:
  - protocol: TCP
    port: 3000
    targetPort: 3000
  type: LoadBalancer
```

#### 4. 部署前端

```yaml
# admin-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: huida-admin
spec:
  replicas: 2
  selector:
    matchLabels:
      app: huida-admin
  template:
    metadata:
      labels:
        app: huida-admin
    spec:
      containers:
      - name: admin
        image: your-registry/huida-admin:latest
        ports:
        - containerPort: 80
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
          limits:
            memory: "256Mi"
            cpu: "200m"
---
apiVersion: v1
kind: Service
metadata:
  name: huida-admin-service
spec:
  selector:
    app: huida-admin
  ports:
  - protocol: TCP
    port: 80
    targetPort: 80
  type: LoadBalancer
```

---

### 传统服务器部署

#### 1. 构建应用

```bash
# 构建所有包
pnpm build

# 构建后端
pnpm --filter @huida/backend-open build

# 构建管理后台
pnpm --filter @huida/admin-console build
```

#### 2. 使用 PM2 运行后端

```bash
# 安装 PM2
npm install -g pm2

# 启动后端
pm2 start packages/backend-open/dist/index.js --name huida-backend

# 保存 PM2 配置
pm2 save

# 设置开机自启
pm2 startup
```

#### 3. 使用 Nginx 托管前端

```nginx
# /etc/nginx/sites-available/huida-admin
server {
    listen 80;
    server_name admin.your-domain.com;

    root /var/www/huida-admin;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api {
        proxy_pass http://localhost:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }
}
```

---

## 环境配置

### 必需环境变量

| 变量名 | 描述 | 示例 |
|--------|------|------|
| `DATABASE_URL` | PostgreSQL 连接字符串 | `postgresql://user:pass@host:5432/dbname` |
| `JWT_SECRET` | JWT 签名密钥 | 随机字符串 |
| `OPENAI_API_KEY` | OpenAI API 密钥 | `sk-xxx` |
| `OPENAI_BASE_URL` | OpenAI API 基础 URL | `https://api.openai.com/v1` |

### 可选环境变量

| 变量名 | 描述 | 默认值 |
|--------|------|--------|
| `PORT` | 后端服务端口 | `3000` |
| `NODE_ENV` | 运行环境 | `development` |
| `LOG_LEVEL` | 日志级别 | `info` |
| `MAX_FILE_SIZE` | 最大文件大小（字节） | `104857600` (100MB) |

---

## 数据库管理

### 运行迁移

```bash
# 开发环境
pnpm --filter @huida/core prisma migrate dev

# 生产环境
pnpm --filter @huida/core prisma migrate deploy
```

### 数据库备份

```bash
# 使用 pg_dump
pg_dump -U huida -h localhost huida > backup_$(date +%Y%m%d).sql

# 或使用 Docker
docker exec postgres pg_dump -U huida huida > backup.sql
```

### 数据库恢复

```bash
# 使用 psql
psql -U huida -h localhost huida < backup_20231201.sql

# 或使用 Docker
docker exec -i postgres psql -U huida huida < backup.sql
```

---

## 监控与日志

### 日志配置

日志使用 Pino，支持结构化日志：

```javascript
// packages/core/src/utils/logger.ts
export const logger = pino({
  level: process.env.LOG_LEVEL || 'info',
  transport: {
    target: 'pino/file',
    options: {
      destination: '/var/log/huida/app.log',
      mkdir: true
    }
  }
});
```

### 监控指标

建议监控以下指标：

- CPU 使用率
- 内存使用率
- 请求响应时间
- 错误率
- 数据库连接数
- 活跃会话数

### 健康检查端点

```bash
curl http://localhost:3000/health
```

响应示例：

```json
{
  "status": "healthy",
  "timestamp": "2024-01-01T00:00:00.000Z",
  "database": "connected",
  "version": "1.0.0"
}
```

---

## 备份与恢复

### 备份策略

建议执行以下备份：

1. **每日备份数据库**
2. **每周备份文件存储**
3. **保留最近 30 天的备份**

### 自动备份脚本

```bash
#!/bin/bash
# backup.sh

DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backups"
DB_NAME="huida"

# 数据库备份
docker exec postgres pg_dump -U huida $DB_NAME | gzip > $BACKUP_DIR/db_$DATE.sql.gz

# 文件存储备份
tar -czf $BACKUP_DIR/files_$DATE.tar.gz /var/lib/huida/files

# 清理 30 天前的备份
find $BACKUP_DIR -name "db_*.sql.gz" -mtime +30 -delete
find $BACKUP_DIR -name "files_*.tar.gz" -mtime +30 -delete
```

### 恢复流程

1. 停止应用服务
2. 恢复数据库备份
3. 恢复文件存储备份
4. 重启应用服务
5. 验证数据完整性

---

## 故障排查

### 常见问题

#### 1. 数据库连接失败

```bash
# 检查数据库状态
docker ps | grep postgres

# 查看数据库日志
docker logs postgres

# 测试连接
psql -U huida -h localhost -d huida
```

#### 2. API 返回 500 错误

```bash
# 查看后端日志
docker logs huida-backend

# 或使用 PM2
pm2 logs huida-backend
```

#### 3. 文件上传失败

检查：
- 文件大小是否超出限制
- 磁盘空间是否充足
- 文件存储目录权限

#### 4. 向量搜索结果不准确

- 检查文档分块配置
- 调整相似度阈值
- 重新生成向量嵌入

### 日志级别调整

```bash
# 临时调整日志级别
export LOG_LEVEL=debug

# 永久调整（.env 文件）
LOG_LEVEL=debug
```

---

## 安全建议

1. **定期更新依赖**: `pnpm update`
2. **使用 HTTPS**: 配置 SSL 证书
3. **限制 CORS**: 只允许可信域名
4. **启用速率限制**: 防止 API 滥用
5. **定期备份**: 自动化备份流程
6. **监控异常**: 设置告警规则

---

## 扩展阅读

- [Prisma 部署指南](https://www.prisma.io/docs/guides/deployment)
- [Fastify 生产最佳实践](https://www.fastify.io/docs/latest/Guides/Production-Ready)
- [PostgreSQL 性能调优](https://wiki.postgresql.org/wiki/Performance_Optimization)
