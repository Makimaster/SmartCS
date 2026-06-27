"""商品对象匹配规则。"""
from app.schemas.recommend import RecommendedProduct

EXPLICIT_PRODUCT_KEYWORDS = [
    "智能手机",
    "手机",
    "蓝牙耳机",
    "耳机",
    "充电器",
    "手机壳",
    "笔记本电脑",
    "电脑",
    "键盘",
    "口红",
    "面膜",
    "香水",
    "奶粉",
    "纸尿裤",
]

ACCESSORY_TERMS_BY_PRODUCT = {
    "手机": {"手机壳", "保护壳", "手机膜", "钢化膜", "支架", "充电器", "数据线", "挂绳"},
    "电脑": {"电脑包", "支架", "散热器", "键盘膜", "保护套", "扩展坞"},
    "笔记本电脑": {"电脑包", "支架", "散热器", "键盘膜", "保护套", "扩展坞"},
    "耳机": {"耳机套", "耳机盒", "保护套", "收纳包"},
}
ACCESSORY_TAGS = {"配件", "周边", "保护", "支架", "耗材"}


def explicit_product_name(slots: dict | None, text: str) -> str:
    """从槽位或原始文本中确定明确商品对象。"""
    if slots:
        product_name = str(slots.get("product_name") or "").strip()
        if product_name:
            return product_name
    matches = [word for word in EXPLICIT_PRODUCT_KEYWORDS if word in text]
    if not matches:
        return ""
    return max(matches, key=len)


def filter_by_product_name(
    products: list[RecommendedProduct],
    product_name: str,
) -> list[RecommendedProduct]:
    """按明确商品对象过滤候选，避免配件冒充主体商品。"""
    if not product_name:
        return products

    name_matches = [
        product for product in products
        if product_name in product.name
    ]
    if name_matches:
        return [
            product for product in name_matches
            if is_strong_product_object_match(product, product_name)
        ]

    return [
        product for product in products
        if product_name in product.description
    ]


def is_strong_product_object_match(product: RecommendedProduct, product_name: str) -> bool:
    """判断商品是否是用户要的主体对象，而不是配件或周边。"""
    if product.name == product_name or product.name.endswith(product_name):
        return True
    if product_name in product.tags:
        return True
    if product_name not in product.name:
        return False
    blocked_terms = ACCESSORY_TERMS_BY_PRODUCT.get(product_name, set())
    text = f"{product.name} {product.description} {' '.join(product.tags)}"
    if any(term in text for term in blocked_terms):
        return False
    if any(tag in ACCESSORY_TAGS for tag in product.tags):
        return False
    return True
