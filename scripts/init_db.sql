-- SmartCS 数据库初始化（容器首次启动自动执行；模块 3 可改用 Alembic 迁移替代）。
-- 这里仅建表，Mock 数据由 scripts/seed_data.py 灌入。

CREATE TABLE IF NOT EXISTS users (
    id          SERIAL PRIMARY KEY,
    phone       VARCHAR(20) UNIQUE NOT NULL,
    name        VARCHAR(50),
    email       VARCHAR(100),
    created_at  TIMESTAMPTZ DEFAULT now(),
    updated_at  TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS products (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(200) NOT NULL,
    category    VARCHAR(50) NOT NULL,
    price       NUMERIC(10,2) NOT NULL,
    stock       INT DEFAULT 0,
    sales_count INT DEFAULT 0,
    description TEXT,
    image_url   VARCHAR(500),
    created_at  TIMESTAMPTZ DEFAULT now(),
    updated_at  TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS orders (
    id           SERIAL PRIMARY KEY,
    user_id      INT NOT NULL REFERENCES users(id),
    total_amount NUMERIC(10,2) NOT NULL,
    status       VARCHAR(20) NOT NULL,
    created_at   TIMESTAMPTZ DEFAULT now(),
    updated_at   TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS order_items (
    id         SERIAL PRIMARY KEY,
    order_id   INT NOT NULL REFERENCES orders(id),
    product_id INT NOT NULL REFERENCES products(id),
    quantity   INT NOT NULL,
    unit_price NUMERIC(10,2) NOT NULL
);

CREATE TABLE IF NOT EXISTS shipments (
    id                 SERIAL PRIMARY KEY,
    order_id           INT NOT NULL REFERENCES orders(id),
    tracking_no        VARCHAR(50),
    carrier            VARCHAR(50),
    status             VARCHAR(50),
    estimated_delivery TIMESTAMPTZ,
    -- 轨迹节点列表，由 seed_data.py 模拟生成：[{time, status, location}]
    tracks             JSONB DEFAULT '[]'::jsonb,
    created_at         TIMESTAMPTZ DEFAULT now(),
    updated_at         TIMESTAMPTZ DEFAULT now()
);

ALTER TABLE shipments
ADD COLUMN IF NOT EXISTS tracks JSONB DEFAULT '[]'::jsonb;

CREATE TABLE IF NOT EXISTS tickets (
    id              SERIAL PRIMARY KEY,
    order_id        INT REFERENCES orders(id),
    user_id         INT NOT NULL REFERENCES users(id),
    type            VARCHAR(20) NOT NULL,  -- return/exchange/refund/complaint
    status          VARCHAR(20) DEFAULT 'pending',
    description     TEXT,
    sentiment_score INT,
    created_at      TIMESTAMPTZ DEFAULT now(),
    updated_at      TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
