-- ============================================================
-- kb-qa-rag v2 业务与审批扩展表（ParadeDB / PostgreSQL 18 同库承载）
-- 用途：支撑 Text2SQL 数据分析、MCP 业务工具调用与 LangGraph Human-in-the-Loop 审批
-- 幂等可重复执行：docker exec -i kb-qa-pg psql -U kbqa -d kbqa < src/kb_qa/db/agent_biz_schema.sql
-- ============================================================

-- 1. 租户表（多品牌私域电商 / 医药健康连锁）
CREATE TABLE IF NOT EXISTS tenants (
    id SERIAL PRIMARY KEY,
    code VARCHAR(32) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    industry VARCHAR(32) NOT NULL CHECK (industry IN ('ecommerce', 'healthcare')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. 商品 / 药品 SKU 表
CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    tenant_id INT NOT NULL REFERENCES tenants(id),
    sku_code VARCHAR(32) UNIQUE NOT NULL,
    name VARCHAR(120) NOT NULL,
    category VARCHAR(64) NOT NULL,
    price NUMERIC(10, 2) NOT NULL,
    stock INT NOT NULL DEFAULT 0,
    requires_prescription BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. 订单表
CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    order_no VARCHAR(40) UNIQUE NOT NULL,
    tenant_id INT NOT NULL REFERENCES tenants(id),
    customer_name VARCHAR(64) NOT NULL,
    channel VARCHAR(32) NOT NULL, -- miniapp / douyin_live / app_ios / app_harmony
    product_id INT NOT NULL REFERENCES products(id),
    quantity INT NOT NULL,
    total_amount NUMERIC(10, 2) NOT NULL,
    status VARCHAR(32) NOT NULL, -- paid / shipped / completed / refund_pending / refunded
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. 售后/退款人工审批任务表（对接 LangGraph interrupt / Command(resume=...)）
CREATE TABLE IF NOT EXISTS approval_tasks (
    id SERIAL PRIMARY KEY,
    tenant_id INT NOT NULL REFERENCES tenants(id),
    thread_id VARCHAR(128) NOT NULL,
    action_type VARCHAR(64) NOT NULL, -- e.g. refund_order
    target_ref VARCHAR(64) NOT NULL,  -- e.g. order_no
    amount NUMERIC(10, 2),
    reason TEXT NOT NULL,
    policy_citation TEXT DEFAULT '',  -- 关联 RAG 检索到的售后制度依据
    status VARCHAR(24) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewer VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_orders_tenant_created ON orders(tenant_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(tenant_id, status);
CREATE INDEX IF NOT EXISTS idx_products_tenant_category ON products(tenant_id, category);
CREATE INDEX IF NOT EXISTS idx_approval_tasks_tenant_status ON approval_tasks(tenant_id, status);

-- 5. 种子数据（模拟私域直播电商 + 医药健康双租户）
INSERT INTO tenants (code, name, industry) VALUES
    ('yxj', '悦享界私域直播', 'ecommerce'),
    ('yzjk', '元知健康大药房', 'healthcare')
ON CONFLICT (code) DO NOTHING;

INSERT INTO products (tenant_id, sku_code, name, category, price, stock, requires_prescription) VALUES
    (1, 'YXJ-001', '胶原蛋白肽礼盒（30支装）', '美妆滋补', 299.00, 420, FALSE),
    (1, 'YXJ-002', '有机冻干益生菌（60条）', '营养保健', 168.00, 850, FALSE),
    (1, 'YXJ-003', '恒温智能养生壶 Pro', '小家电', 389.00, 95, FALSE),
    (1, 'YXJ-004', '深海鱼油软胶囊（120粒）', '营养保健', 219.00, 310, FALSE),
    (2, 'YZ-101', '布洛芬缓释胶囊（24粒）', '解热镇痛', 28.50, 1200, FALSE),
    (2, 'YZ-102', '阿莫西林克拉维酸钾片', '抗感染处方药', 46.00, 340, TRUE),
    (2, 'YZ-103', '智能蓝牙电子血压计', '家用器械', 269.00, 150, FALSE),
    (2, 'YZ-104', '医用重组胶原蛋白敷料（5片）', '医美敷料', 158.00, 520, FALSE)
ON CONFLICT (sku_code) DO NOTHING;

INSERT INTO orders (order_no, tenant_id, customer_name, channel, product_id, quantity, total_amount, status, created_at) VALUES
    ('ORD-20261201-001', 1, '陈女士', 'douyin_live', 1, 2, 598.00, 'completed', NOW() - INTERVAL '10 days'),
    ('ORD-20261203-002', 1, '林先生', 'miniapp',     2, 1, 168.00, 'shipped',   NOW() - INTERVAL '8 days'),
    ('ORD-20261205-003', 1, '周女士', 'app_harmony', 3, 1, 389.00, 'paid',      NOW() - INTERVAL '6 days'),
    ('ORD-20261207-004', 1, '吴女士', 'douyin_live', 1, 1, 299.00, 'completed', NOW() - INTERVAL '4 days'),
    ('ORD-20261208-005', 1, '郑先生', 'app_ios',     4, 3, 657.00, 'shipped',   NOW() - INTERVAL '3 days'),
    ('ORD-20261210-006', 1, '黄女士', 'miniapp',     2, 2, 336.00, 'paid',      NOW() - INTERVAL '1 day'),
    ('ORD-20261202-101', 2, '张先生', 'miniapp',     5, 3, 85.50,  'completed', NOW() - INTERVAL '9 days'),
    ('ORD-20261204-102', 2, '刘女士', 'app_harmony', 7, 1, 269.00, 'shipped',   NOW() - INTERVAL '7 days'),
    ('ORD-20261206-103', 2, '李先生', 'miniapp',     6, 2, 92.00,  'completed', NOW() - INTERVAL '5 days'),
    ('ORD-20261209-104', 2, '王女士', 'app_ios',     8, 2, 316.00, 'paid',      NOW() - INTERVAL '2 days')
ON CONFLICT (order_no) DO NOTHING;

-- 6. 创建专用只读 SQL 角色（Text2SQL 纵深防御：仅授予业务分析三张表的 SELECT 权限）
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'readonly_analyst') THEN
        CREATE ROLE readonly_analyst LOGIN PASSWORD 'readonly_dev_only';
    END IF;
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO readonly_analyst', current_database());
END
$$;

GRANT USAGE ON SCHEMA public TO readonly_analyst;
GRANT SELECT ON tenants, products, orders TO readonly_analyst;
