"""Text2SQL 业务表结构 Prompt（与 agent_biz_schema.sql 严格同步，仅暴露允许只读查询的三张表）。"""

from __future__ import annotations

TEXT2SQL_SCHEMA_DDL = """
-- 允许只读查询的企业业务表（PostgreSQL 18）：
TABLE departments (
    code VARCHAR(64) PRIMARY KEY,       -- 部门编码: public / ops_dept / rd_dept / finance_dept / hr_dept
    name VARCHAR(100) NOT NULL,         -- 部门名称
    description TEXT
);

TABLE products (
    id BIGINT PRIMARY KEY,
    department_code VARCHAR(64) NOT NULL REFERENCES departments(code),
    sku_code VARCHAR(32) UNIQUE NOT NULL,
    name VARCHAR(120) NOT NULL,
    category VARCHAR(64) NOT NULL,      -- 实际取值: 软件订阅 / 智能硬件 / 专业服务 / 研发备件 / 核心元件 / 财务套件 / 售后维保；研发硬件备件包含“研发备件”和“核心元件”
    price NUMERIC(12, 2) NOT NULL,
    stock INT NOT NULL,
    is_restricted BOOLEAN NOT NULL
);

TABLE orders (
    id BIGINT PRIMARY KEY,
    order_no VARCHAR(40) UNIQUE NOT NULL,
    department_code VARCHAR(64) NOT NULL REFERENCES departments(code),
    customer_name VARCHAR(64) NOT NULL,
    channel VARCHAR(32) NOT NULL,       -- enterprise_portal / miniapp / wecom / app_harmony
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    status VARCHAR(32) NOT NULL,        -- paid / shipped / completed / refund_pending / refunded
    created_at TIMESTAMPTZ NOT NULL
);
""".strip()


def build_text2sql_messages(
    question: str,
    *,
    allowed_departments: list[str],
    previous_sql: str = "",
    previous_error: str = "",
) -> list[dict[str, str]]:
    dept_hint = (
        "全公司所有部门"
        if "*" in allowed_departments
        else ", ".join(allowed_departments)
    )
    system = (
        "你是企业数据分析 SQL 专家。请仅根据下方 PostgreSQL 表结构生成一条只读 SELECT 查询：\n"
        "1. 只能查询 departments、products、orders 三张表，严禁访问系统表或审批/审计表；\n"
        "2. 只能输出单条 SELECT（允许 CTE / JOIN / 聚合），严禁分号拼接或写操作；\n"
        "3. 日期过滤请使用范围比较（如 created_at >= NOW() - INTERVAL '14 days'），不要对索引列套函数；\n"
        "4. 过滤枚举值必须使用表结构中注释的真实中文取值；不确定时省略该过滤条件，严禁臆造英文枚举；\n"
        "5. 直接输出纯 SQL（可包裹在 ```sql ... ``` 中），不要多余解释。\n\n"
        f"{TEXT2SQL_SCHEMA_DDL}"
    )
    user = f"当前用户可访问部门范围：{dept_hint}\n业务问题：{question}"
    if previous_sql and previous_error:
        user += (
            f"\n\n上一次生成的 SQL 未通过校验或执行失败：\n```sql\n{previous_sql}\n```\n"
            f"失败原因：{previous_error}\n请修正后重新输出单条合法的只读 PostgreSQL SELECT 语句："
        )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
