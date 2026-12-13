-- ============================================================
-- Huida（慧答）v2 单企业私有化业务与审批扩展表（ParadeDB / PostgreSQL 18 同库承载）
-- 定位：一企一部署内网架构，以 departments（部门）替代 SaaS 多租户，
--       写事务由 Java 业务核心独占，Python AI 引擎仅持 readonly_analyst 只读查数。
-- 幂等可重复执行：docker exec -i huida-pg psql -U huida -d huida < src/huida/db/agent_biz_schema.sql
-- ============================================================

-- 1. 企业内部部门表（与知识库 department_code / RBAC 角色对齐）
CREATE TABLE IF NOT EXISTS departments (
    code        VARCHAR(64) PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. 企业商品 / 服务 SKU 表（按负责部门归属）
CREATE TABLE IF NOT EXISTS products (
    id              BIGSERIAL PRIMARY KEY,
    department_code VARCHAR(64) NOT NULL REFERENCES departments(code),
    sku_code        VARCHAR(32) UNIQUE NOT NULL,
    name            VARCHAR(120) NOT NULL,
    category        VARCHAR(64) NOT NULL,
    price           NUMERIC(12, 2) NOT NULL,
    stock           INT NOT NULL DEFAULT 0,
    is_restricted   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. 企业订单表（退款流转由 Java @Transactional + SELECT ... FOR UPDATE 独占写）
CREATE TABLE IF NOT EXISTS orders (
    id              BIGSERIAL PRIMARY KEY,
    order_no        VARCHAR(40) UNIQUE NOT NULL,
    department_code VARCHAR(64) NOT NULL REFERENCES departments(code),
    customer_name   VARCHAR(64) NOT NULL,
    channel         VARCHAR(32) NOT NULL, -- enterprise_portal / miniapp / wecom / app_harmony
    product_id      BIGINT NOT NULL REFERENCES products(id),
    quantity        INT NOT NULL,
    total_amount    NUMERIC(12, 2) NOT NULL,
    status          VARCHAR(32) NOT NULL, -- paid / shipped / completed / refund_pending / refunded
    previous_status VARCHAR(32) NOT NULL DEFAULT '',
    refund_reason   TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. 内部高危操作 / 大额退款人工审批任务表（对接 LangGraph interrupt / Command(resume=...)）
CREATE TABLE IF NOT EXISTS approval_tasks (
    id              BIGSERIAL PRIMARY KEY,
    department_code VARCHAR(64) NOT NULL REFERENCES departments(code),
    thread_id       VARCHAR(128) NOT NULL,
    action_type     VARCHAR(64) NOT NULL, -- e.g. refund_order
    target_ref      VARCHAR(64) NOT NULL, -- e.g. order_no
    amount          NUMERIC(12, 2),
    reason          TEXT NOT NULL,
    policy_citation TEXT NOT NULL DEFAULT '', -- 关联 RAG 检索到的售后/内控制度依据
    requester       VARCHAR(64) NOT NULL DEFAULT 'system',
    status          VARCHAR(24) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewer        VARCHAR(64),
    review_comment  TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at     TIMESTAMPTZ
);

-- 复合索引（遵循最左前缀原则，支撑按部门过滤 + 时间倒序/状态查询与行锁）
CREATE INDEX IF NOT EXISTS idx_orders_dept_created ON orders(department_code, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_orders_dept_status ON orders(department_code, status);
CREATE INDEX IF NOT EXISTS idx_products_dept_category ON products(department_code, category);
CREATE INDEX IF NOT EXISTS idx_approval_tasks_dept_status ON approval_tasks(department_code, status, created_at DESC);

-- 数据库物理幂等兜底：同一目标同一动作同一时刻仅允许存在 1 条 pending 审批单
CREATE UNIQUE INDEX IF NOT EXISTS uq_approval_pending_target
    ON approval_tasks (action_type, target_ref)
    WHERE status = 'pending';

-- 5. 单企业默认组织与业务种子数据
INSERT INTO departments (code, name, description) VALUES
    ('public',       '全员公共',   '面向全公司员工开放的公共制度与产品知识'),
    ('ops_dept',     '运营与售后部', '负责客户订单履约、售后退款与全渠道客服'),
    ('rd_dept',      '研发中心',   '负责企业硬件、软件平台研发与技术支持'),
    ('finance_dept', '财务部',     '负责经营报表核算、大额退款复核与税务合规'),
    ('hr_dept',      '人事行政部', '负责员工考勤、薪酬福利与内部行政规范')
ON CONFLICT (code) DO NOTHING;

INSERT INTO products (department_code, sku_code, name, category, price, stock, is_restricted) VALUES
    ('ops_dept',     'HD-OPS-001', '智检通企业版年度授权',     '软件订阅', 299.00, 420, FALSE),
    ('ops_dept',     'HD-OPS-002', '智能工单语音分析增值包',   '软件订阅', 168.00, 850, FALSE),
    ('ops_dept',     'HD-OPS-003', '边缘算力采集网关 Pro',     '智能硬件', 389.00,  95, FALSE),
    ('ops_dept',     'HD-OPS-004', '企业私有化实施服务包',     '专业服务', 219.00, 310, FALSE),
    ('rd_dept',      'HD-RD-101',  '高精度工业温湿度传感器',   '研发备件',  85.50, 620, FALSE),
    ('rd_dept',      'HD-RD-102',  '加密安全芯片模组（内部）', '核心元件', 269.00, 150, TRUE),
    ('finance_dept', 'HD-FIN-201', '财税合规审计报表套件',     '财务套件', 316.00, 180, TRUE),
    ('ops_dept',     'HD-OPS-005', '标准售后服务延长卡',       '售后维保', 158.00, 520, FALSE)
ON CONFLICT (sku_code) DO NOTHING;

INSERT INTO orders (order_no, department_code, customer_name, channel, product_id, quantity, total_amount, status, created_at)
SELECT v.order_no, v.department_code, v.customer_name, v.channel, p.id, v.quantity, v.total_amount, v.status, v.created_at
FROM (VALUES
    ('ORD-20261201-001', 'ops_dept',     '陈女士（华南大区）', 'wecom',            'HD-OPS-001', 2, 598.00, 'completed', NOW() - INTERVAL '10 days'),
    ('ORD-20261203-002', 'ops_dept',     '林先生（华东大区）', 'miniapp',          'HD-OPS-002', 1, 168.00, 'shipped',   NOW() - INTERVAL '8 days'),
    ('ORD-20261205-003', 'ops_dept',     '周女士（华北大区）', 'app_harmony',      'HD-OPS-003', 1, 389.00, 'paid',      NOW() - INTERVAL '6 days'),
    ('ORD-20261207-004', 'ops_dept',     '吴女士（华南大区）', 'wecom',            'HD-OPS-001', 1, 299.00, 'completed', NOW() - INTERVAL '4 days'),
    ('ORD-20261208-005', 'ops_dept',     '郑先生（西南大区）', 'enterprise_portal','HD-OPS-004', 3, 657.00, 'shipped',   NOW() - INTERVAL '3 days'),
    ('ORD-20261210-006', 'ops_dept',     '黄女士（华东大区）', 'miniapp',          'HD-OPS-002', 2, 336.00, 'paid',      NOW() - INTERVAL '1 day'),
    ('ORD-20261202-101', 'rd_dept',      '张工（硬件实验室）', 'enterprise_portal','HD-RD-101',  2, 171.00, 'completed', NOW() - INTERVAL '9 days'),
    ('ORD-20261204-102', 'rd_dept',      '刘工（产线测试组）', 'app_harmony',      'HD-RD-102',  1, 269.00, 'shipped',   NOW() - INTERVAL '7 days'),
    ('ORD-20261209-104', 'finance_dept', '王经理（集团财务）', 'enterprise_portal','HD-FIN-201', 1, 316.00, 'paid',      NOW() - INTERVAL '2 days')
) AS v(order_no, department_code, customer_name, channel, sku_code, quantity, total_amount, status, created_at)
JOIN products p ON p.sku_code = v.sku_code
ON CONFLICT (order_no) DO NOTHING;

-- 6. 创建专用只读 SQL 角色（Text2SQL 纵深防御：仅授予业务分析三张表的 SELECT 权限，禁止访问审批单与审计日志）
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'readonly_analyst') THEN
        CREATE ROLE readonly_analyst LOGIN PASSWORD 'readonly_dev_only';
    END IF;
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO readonly_analyst', current_database());
END
$$;

GRANT USAGE ON SCHEMA public TO readonly_analyst;
GRANT SELECT ON departments, products, orders TO readonly_analyst;
