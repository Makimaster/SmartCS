"""推荐类目与意图词表。"""

DB_CATEGORY_ALIASES = {
    "3C": "3C数码",
    "数码": "3C数码",
    "食品零食": "食品",
    "零食": "食品",
    "家居百货": "家居",
    "美妆护肤": "美妆",
    "服饰配件": "服饰",
}
VIRTUAL_CATEGORY_INTENTS = {"礼品"}
CATEGORY_EQUIVALENTS = [
    {"3C", "数码", "3C数码"},
    {"食品", "食品零食", "零食"},
    {"家居", "家居百货"},
    {"美妆", "美妆护肤"},
    {"服饰", "服饰配件"},
]
POPULAR_CATEGORIES = ["3C数码", "服饰", "美妆", "食品", "家居"]
SEMANTIC_CATEGORY_WORDS = [
    "礼品",
    "礼物",
    "手机壳",
    "耳机",
    "键盘",
    "数码",
    "手机",
    "电脑",
    "充电",
    "零食",
    "饼干",
    "夜宵",
    "食品",
    "吃的",
    "饮料",
    "牛奶",
    "坚果",
    "护肤",
    "口红",
    "洁面",
    "美妆",
    "化妆",
    "面膜",
    "衣服",
    "裤子",
    "裙子",
    "鞋",
    "帽子",
    "服饰",
    "家居",
    "桌子",
    "椅子",
    "床",
    "收纳",
    "窗帘",
]


def db_category(category: str | None) -> str:
    """把用户意图类目规范化为真实商品表类目。"""
    if not category:
        return ""
    if category in VIRTUAL_CATEGORY_INTENTS:
        return ""
    return DB_CATEGORY_ALIASES.get(category, category)


def normalize_category(category: object) -> str | None:
    """规范化外部输入类目，空值返回 None。"""
    if category is None or category == "":
        return None
    value = str(category).strip()
    return DB_CATEGORY_ALIASES.get(value, value)


def category_family(category: str | None) -> set[str]:
    """返回类目同义族，用于过滤和排序的一致判断。"""
    if not category:
        return set()
    normalized = db_category(category)
    for family in CATEGORY_EQUIVALENTS:
        if category in family or normalized in family:
            return family
    return {category, normalized}


def categories_match(left: str | None, right: str | None) -> bool:
    """判断两个类目是否语义等价。"""
    if not left or not right:
        return False
    if left == right:
        return True
    return bool(category_family(left) & category_family(right))
