"""Mock 商品池。

用于没有真实商品标签和评分数据时跑通推荐闭环。后续接模块 3 商品表时，
保持输出 RecommendedProduct 结构不变。
"""
from app.schemas.recommend import RecommendedProduct

CATEGORY_ALIASES = {
    "食品": "食品零食",
    "家居": "家居百货",
    "美妆": "美妆护肤",
    "服饰": "服饰配件",
}

MOCK_PRODUCTS: list[dict] = [
    {
        "product_id": 101,
        "name": "香薰蜡烛礼盒",
        "category": "礼品",
        "price": 188,
        "description": "小众香型，适合纪念日和生日送礼。",
        "tags": ["送女友", "精致", "治愈", "生日", "纪念日", "100-200"],
        "image_url": "https://example.com/products/101.png",
        "sales_count": 920,
        "rating": 4.9,
    },
    {
        "product_id": 102,
        "name": "星黛露毛绒公仔",
        "category": "礼品",
        "price": 159,
        "description": "高颜值毛绒公仔，适合女生和情侣送礼。",
        "tags": ["送女友", "高颜值", "治愈", "情侣", "生日", "100-200"],
        "image_url": "https://example.com/products/102.png",
        "sales_count": 1180,
        "rating": 4.8,
    },
    {
        "product_id": 103,
        "name": "定制刻字手链",
        "category": "礼品",
        "price": 129,
        "description": "支持刻字，适合纪念日表达心意。",
        "tags": ["送女友", "精致", "小众", "纪念日", "100-200"],
        "image_url": "https://example.com/products/103.png",
        "sales_count": 740,
        "rating": 4.7,
    },
    {
        "product_id": 104,
        "name": "男士真皮卡包",
        "category": "礼品",
        "price": 199,
        "description": "简洁耐用，适合送男友或父亲。",
        "tags": ["送男友", "长辈", "实用", "通勤", "100-200"],
        "image_url": "https://example.com/products/104.png",
        "sales_count": 610,
        "rating": 4.6,
    },
    {
        "product_id": 105,
        "name": "茶具礼盒套装",
        "category": "礼品",
        "price": 268,
        "description": "适合长辈和商务场景的实用礼盒。",
        "tags": ["长辈", "实用", "商务", "节日送礼", "200-500"],
        "image_url": "https://example.com/products/105.png",
        "sales_count": 530,
        "rating": 4.8,
    },
    {
        "product_id": 201,
        "name": "透明防摔手机壳",
        "category": "3C数码",
        "price": 39,
        "description": "四角防摔，适合日常通勤使用。",
        "tags": ["手机配件", "实用", "平价", "通勤", "百元内"],
        "image_url": "https://example.com/products/201.png",
        "sales_count": 2450,
        "rating": 4.7,
    },
    {
        "product_id": 202,
        "name": "无线蓝牙耳机",
        "category": "3C数码",
        "price": 199,
        "description": "低延迟，适合通勤、学习和运动。",
        "tags": ["数码", "学生党", "通勤", "实用", "100-200"],
        "image_url": "https://example.com/products/202.png",
        "sales_count": 1320,
        "rating": 4.6,
    },
    {
        "product_id": 203,
        "name": "桌面无线充电支架",
        "category": "3C数码",
        "price": 89,
        "description": "适合办公桌和宿舍桌面整理。",
        "tags": ["桌面", "宿舍", "实用", "收纳", "百元内"],
        "image_url": "https://example.com/products/203.png",
        "sales_count": 840,
        "rating": 4.5,
    },
    {
        "product_id": 204,
        "name": "机械键盘入门款",
        "category": "3C数码",
        "price": 239,
        "description": "适合学生党和办公人群的高性价比键盘。",
        "tags": ["学生党", "办公", "高颜值", "实用", "200-500"],
        "image_url": "https://example.com/products/204.png",
        "sales_count": 680,
        "rating": 4.6,
    },
    {
        "product_id": 301,
        "name": "桌面收纳盒三件套",
        "category": "家居百货",
        "price": 49,
        "description": "适合宿舍和办公桌收纳。",
        "tags": ["收纳", "宿舍", "学生党", "实用", "百元内"],
        "image_url": "https://example.com/products/301.png",
        "sales_count": 1560,
        "rating": 4.8,
    },
    {
        "product_id": 302,
        "name": "迷你加湿器",
        "category": "家居百货",
        "price": 69,
        "description": "小巧安静，适合宿舍和办公桌。",
        "tags": ["宿舍", "办公", "治愈", "实用", "百元内"],
        "image_url": "https://example.com/products/302.png",
        "sales_count": 1210,
        "rating": 4.7,
    },
    {
        "product_id": 303,
        "name": "高颜值床头小夜灯",
        "category": "家居百货",
        "price": 79,
        "description": "柔和灯光，适合卧室和宿舍氛围布置。",
        "tags": ["高颜值", "治愈", "宿舍", "居家", "百元内"],
        "image_url": "https://example.com/products/303.png",
        "sales_count": 980,
        "rating": 4.8,
    },
    {
        "product_id": 304,
        "name": "便携电热饭盒",
        "category": "家居百货",
        "price": 169,
        "description": "适合上班族和学生带饭。",
        "tags": ["实用", "学生党", "白领", "通勤", "100-200"],
        "image_url": "https://example.com/products/304.png",
        "sales_count": 730,
        "rating": 4.5,
    },
    {
        "product_id": 401,
        "name": "每日坚果礼盒",
        "category": "食品零食",
        "price": 99,
        "description": "独立包装，适合办公室和家庭分享。",
        "tags": ["零食", "健康", "实用", "办公室", "百元内"],
        "image_url": "https://example.com/products/401.png",
        "sales_count": 2100,
        "rating": 4.7,
    },
    {
        "product_id": 402,
        "name": "进口曲奇饼干礼盒",
        "category": "食品零食",
        "price": 128,
        "description": "包装精致，适合节日送礼。",
        "tags": ["零食", "送礼", "精致", "节日送礼", "100-200"],
        "image_url": "https://example.com/products/402.png",
        "sales_count": 870,
        "rating": 4.6,
    },
    {
        "product_id": 403,
        "name": "宿舍夜宵零食箱",
        "category": "食品零食",
        "price": 59,
        "description": "多口味组合，适合学生宿舍囤货。",
        "tags": ["学生党", "宿舍", "零食", "平价", "百元内"],
        "image_url": "https://example.com/products/403.png",
        "sales_count": 1680,
        "rating": 4.5,
    },
    {
        "product_id": 501,
        "name": "氨基酸洁面乳",
        "category": "美妆护肤",
        "price": 89,
        "description": "温和清洁，适合日常护肤入门。",
        "tags": ["女生", "护肤", "实用", "平价", "百元内"],
        "image_url": "https://example.com/products/501.png",
        "sales_count": 1470,
        "rating": 4.7,
    },
    {
        "product_id": 502,
        "name": "口红热门色号套装",
        "category": "美妆护肤",
        "price": 219,
        "description": "热门色号组合，适合送礼。",
        "tags": ["送女友", "女生", "精致", "高颜值", "200-500"],
        "image_url": "https://example.com/products/502.png",
        "sales_count": 990,
        "rating": 4.8,
    },
    {
        "product_id": 503,
        "name": "护手霜礼盒",
        "category": "美妆护肤",
        "price": 139,
        "description": "多香型组合，适合秋冬送礼。",
        "tags": ["送女友", "女生", "精致", "治愈", "100-200"],
        "image_url": "https://example.com/products/503.png",
        "sales_count": 760,
        "rating": 4.7,
    },
    {
        "product_id": 601,
        "name": "羊绒围巾",
        "category": "服饰配件",
        "price": 299,
        "description": "柔软保暖，适合送长辈或伴侣。",
        "tags": ["长辈", "送女友", "实用", "节日送礼", "200-500"],
        "image_url": "https://example.com/products/601.png",
        "sales_count": 620,
        "rating": 4.8,
    },
    {
        "product_id": 602,
        "name": "棒球帽基础款",
        "category": "服饰配件",
        "price": 79,
        "description": "百搭款，适合通勤和旅行。",
        "tags": ["男生", "女生", "通勤", "旅行", "百元内"],
        "image_url": "https://example.com/products/602.png",
        "sales_count": 1110,
        "rating": 4.5,
    },
    {
        "product_id": 603,
        "name": "小众设计耳饰",
        "category": "服饰配件",
        "price": 119,
        "description": "轻巧精致，适合日常搭配和送礼。",
        "tags": ["送女友", "女生", "精致", "小众", "100-200"],
        "image_url": "https://example.com/products/603.png",
        "sales_count": 820,
        "rating": 4.7,
    },
    {
        "product_id": 701,
        "name": "旅行洗漱收纳包",
        "category": "旅行用品",
        "price": 45,
        "description": "防水分区，适合短途旅行。",
        "tags": ["旅行", "收纳", "实用", "平价", "百元内"],
        "image_url": "https://example.com/products/701.png",
        "sales_count": 930,
        "rating": 4.6,
    },
    {
        "product_id": 702,
        "name": "便携颈枕",
        "category": "旅行用品",
        "price": 89,
        "description": "适合长途出行和午休。",
        "tags": ["旅行", "实用", "白领", "治愈", "百元内"],
        "image_url": "https://example.com/products/702.png",
        "sales_count": 680,
        "rating": 4.5,
    },
]


def _to_product(item: dict, score: float = 0, reason: str = "") -> RecommendedProduct:
    return RecommendedProduct(
        product_id=item["product_id"],
        name=item["name"],
        category=item["category"],
        price=float(item["price"]),
        description=item["description"],
        tags=list(item["tags"]),
        image_url=item.get("image_url"),
        score=score,
        reason=reason,
    )


def list_products(category: str | None = None, limit: int | None = None) -> list[RecommendedProduct]:
    items = MOCK_PRODUCTS
    if category:
        category = CATEGORY_ALIASES.get(category, category)
        items = [item for item in items if item["category"] == category]
    products = [_to_product(item) for item in items]
    if limit is not None:
        return products[:limit]
    return products


def find_product(product_id: int) -> RecommendedProduct | None:
    for item in MOCK_PRODUCTS:
        if item["product_id"] == product_id:
            return _to_product(item)
    return None


def product_metric(product_id: int, key: str, default: float = 0) -> float:
    for item in MOCK_PRODUCTS:
        if item["product_id"] == product_id:
            return float(item.get(key, default))
    return default
