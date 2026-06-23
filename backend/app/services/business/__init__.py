"""模块 3：业务服务层（订单 / 物流 / 售后 / 商品）。

子模块按业务实体拆分；模块 5 Agent 编排直接 import 这些函数注册为 Tool：
    from app.services.business import order_service, logistics_service,
                                       ticket_service, product_service
"""
from app.services.business import (  # noqa: F401  re-export
    logistics_service,
    order_service,
    product_service,
    ticket_service,
)

__all__ = ["order_service", "logistics_service", "ticket_service", "product_service"]
