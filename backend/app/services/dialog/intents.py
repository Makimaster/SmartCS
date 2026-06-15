"""意图分类体系（模块 2.1）。"""
from enum import Enum


class Intent(str, Enum):
    FAQ_QUERY = "FAQ_QUERY"  # 产品咨询、政策咨询
    ORDER_STATUS = "ORDER_STATUS"  # 查订单、查物流
    AFTER_SALES = "AFTER_SALES"  # 退货、换货、退款、投诉
    PRODUCT_RECOMMEND = "PRODUCT_RECOMMEND"  # 求推荐、求对比
    CHITCHAT = "CHITCHAT"  # 问候、感谢、闲聊
    ESCALATE_HUMAN = "ESCALATE_HUMAN"  # 要求转人工


# 置信度低于此阈值时降级为 FAQ 查询
CONFIDENCE_THRESHOLD = 0.6
