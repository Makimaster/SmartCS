"""Mock 数据生成脚本（模块 0 骨架 + 模块 3 完善）。

生成：100 用户 / 500 商品 / 2000 订单 / 100 工单 + 物流轨迹。
用法：
    cd backend && pip install -r requirements.txt
    python ../scripts/seed_data.py
依赖数据库已建表（docker compose 起 postgres 时会自动执行 init_db.sql）。

注意：这是可运行的骨架版（写入基础规模数据），模块 3 负责按规划补全
品类分布、订单状态权重、5 家快递公司轨迹等细节。
"""
import random

import psycopg2  # 简单脚本用同步驱动即可，避免和异步栈耦合

# 与 docker-compose / .env 默认值一致；本地直连请按需调整
DSN = "host=localhost port=5432 dbname=smartcs user=smartcs password=smartcs"

CATEGORIES = ["3C数码", "服饰", "美妆", "食品", "家居"]
ORDER_STATUS = ["待付款", "已付款", "已发货", "已完成", "已取消"]
CARRIERS = ["顺丰速运", "中通快递", "圆通速递", "韵达快递", "京东物流"]


def seed():
    conn = psycopg2.connect(DSN)
    conn.autocommit = True
    cur = conn.cursor()

    # 用户
    user_ids = []
    for i in range(100):
        cur.execute(
            "INSERT INTO users (phone, name) VALUES (%s, %s) "
            "ON CONFLICT (phone) DO NOTHING RETURNING id",
            (f"138{i:08d}", f"用户{i}"),
        )
        row = cur.fetchone()
        if row:
            user_ids.append(row[0])

    # 商品
    product_ids = []
    for i in range(500):
        cur.execute(
            "INSERT INTO products (name, category, price, stock, sales_count, description) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (
                f"商品{i}",
                random.choice(CATEGORIES),
                round(random.uniform(9.9, 999), 2),
                random.randint(0, 1000),
                random.randint(0, 5000),
                f"这是商品{i}的描述。",
            ),
        )
        product_ids.append(cur.fetchone()[0])

    # 订单 + 明细 + 物流
    for _ in range(2000):
        if not user_ids:
            break
        uid = random.choice(user_ids)
        status = random.choice(ORDER_STATUS)
        cur.execute(
            "INSERT INTO orders (user_id, total_amount, status) VALUES (%s, %s, %s) RETURNING id",
            (uid, 0, status),
        )
        oid = cur.fetchone()[0]

        total = 0.0
        for _ in range(random.randint(1, 3)):
            pid = random.choice(product_ids)
            qty = random.randint(1, 3)
            price = round(random.uniform(9.9, 999), 2)
            total += price * qty
            cur.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) "
                "VALUES (%s, %s, %s, %s)",
                (oid, pid, qty, price),
            )
        cur.execute("UPDATE orders SET total_amount=%s WHERE id=%s", (round(total, 2), oid))

        if status in ("已发货", "已完成"):
            cur.execute(
                "INSERT INTO shipments (order_id, tracking_no, carrier, status) "
                "VALUES (%s, %s, %s, %s)",
                (oid, f"SF{random.randint(10**11, 10**12)}", random.choice(CARRIERS), status),
            )

    # 售后工单
    for _ in range(100):
        if not user_ids:
            break
        cur.execute(
            "INSERT INTO tickets (user_id, type, status, description) VALUES (%s, %s, %s, %s)",
            (
                random.choice(user_ids),
                random.choice(["return", "exchange", "refund", "complaint"]),
                random.choice(["pending", "processing", "done"]),
                "模拟售后工单",
            ),
        )

    cur.close()
    conn.close()
    print("✅ Mock 数据生成完成。")


if __name__ == "__main__":
    seed()
