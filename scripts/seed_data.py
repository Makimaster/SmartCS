"""Mock 数据生成脚本（模块 3）。

生成：100 用户 / 500 商品 / 2000 订单 / 100 工单 + 物流轨迹。

特性：
- 幂等：先 TRUNCATE 全表（CASCADE），再灌入；反复执行不会重复积累。
- 真实感：使用 faker 生成中文姓名/描述；类目均衡；订单状态按权重分布；
  5 家快递公司随机；物流轨迹根据 status 模拟 1~4 个节点。

用法：
    cd backend && pip install -r requirements.txt
    python ../scripts/seed_data.py

依赖数据库已建表（docker compose 起 postgres 时会自动执行 init_db.sql）。
"""
import json
import os
import random
import sys
import asyncio
from datetime import datetime, timedelta
from pathlib import Path

import psycopg2  # 简单脚本用同步驱动即可，避免和异步栈耦合
from faker import Faker

# 让脚本能 import backend.app.config，直接复用同一份 .env 配置。
# 失败时回退到环境变量 / 默认值，保证脚本独立可用。
_BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(_BACKEND_DIR))
try:
    from app.config import settings  # type: ignore

    DSN = (
        f"host={settings.POSTGRES_HOST} port={settings.POSTGRES_PORT} "
        f"dbname={settings.POSTGRES_DB} "
        f"user={settings.POSTGRES_USER} password={settings.POSTGRES_PASSWORD}"
    )
except Exception:  # noqa: BLE001
    DSN = (
        f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
        f"port={os.getenv('POSTGRES_PORT', '5432')} "
        f"dbname={os.getenv('POSTGRES_DB', 'smartcs')} "
        f"user={os.getenv('POSTGRES_USER', 'smartcs')} "
        f"password={os.getenv('POSTGRES_PASSWORD', 'smartcs')}"
    )

CATEGORIES = ["3C数码", "服饰", "美妆", "食品", "家居", "奢侈品", "母婴", "运动户外"]
PRODUCTS_PER_CATEGORY = 100
# 订单状态按真实场景加权
ORDER_STATUS_WEIGHTED = [
    ("已完成", 40),
    ("已发货", 25),
    ("已付款", 15),
    ("待付款", 10),
    ("已取消", 10),
]
CARRIERS = ["顺丰速运", "中通快递", "圆通速递", "韵达快递", "京东物流"]
TICKET_TYPES = ["return", "exchange", "refund", "complaint"]
TICKET_STATUS = ["pending", "processing", "done"]

PRICE_TIERS = {
    "budget": (19.9, 199.0),
    "standard": (199.0, 999.0),
    "premium": (999.0, 4999.0),
    "luxury": (4999.0, 49999.0),
}
CATEGORY_PRICE_TIERS = {
    "服饰": {
        "budget": (29, 199),
        "standard": (199, 899),
        "premium": (899, 2999),
        "luxury": (2999, 8999),
    },
    "美妆": {
        "budget": (19, 129),
        "standard": (129, 599),
        "premium": (599, 1999),
        "luxury": (1999, 6999),
    },
    "食品": {
        "budget": (9.9, 59),
        "standard": (59, 199),
        "premium": (199, 699),
        "luxury": (699, 2999),
    },
    "家居": {
        "budget": (19, 199),
        "standard": (199, 999),
        "premium": (999, 3999),
        "luxury": (3999, 19999),
    },
    "母婴": {
        "budget": (19, 199),
        "standard": (199, 999),
        "premium": (999, 3999),
        "luxury": (3999, 12999),
    },
    "运动户外": {
        "budget": (29, 199),
        "standard": (199, 999),
        "premium": (999, 4999),
        "luxury": (4999, 29999),
    },
    "奢侈品": {
        "budget": (699, 1999),
        "standard": (1999, 6999),
        "premium": (6999, 29999),
        "luxury": (29999, 199999),
    },
}
ANCHOR_PRODUCTS = {
    "3C数码": ["智能手机", "蓝牙耳机", "充电器", "笔记本电脑"],
    "服饰": ["运动鞋", "羽绒服", "连衣裙"],
    "美妆": ["口红", "精华液", "香水"],
    "食品": ["坚果礼盒", "巧克力", "咖啡"],
    "家居": ["四件套", "台灯", "餐具套装"],
    "奢侈品": ["手提包", "机械腕表", "钻石项链"],
    "母婴": ["婴儿奶粉", "婴儿推车", "安全座椅"],
    "运动户外": ["跑步鞋", "冲锋衣", "运动手表"],
}

PRODUCT_PRICE_RANGES = {
    "智能手机": {
        "budget": (599, 1299),
        "standard": (1299, 2999),
        "premium": (2999, 6999),
        "luxury": (6999, 15999),
    },
    "蓝牙耳机": {
        "budget": (39, 199),
        "standard": (199, 699),
        "premium": (699, 1999),
        "luxury": (1999, 4999),
    },
    "充电器": {
        "budget": (19, 69),
        "standard": (69, 199),
        "premium": (199, 699),
        "luxury": (699, 1999),
    },
    "笔记本电脑": {
        "budget": (1999, 3999),
        "standard": (3999, 7999),
        "premium": (7999, 15999),
        "luxury": (15999, 39999),
    },
}

# ---- 商品词库（按类目） ----
BRANDS = {
    "3C数码": [
        "华为", "小米", "苹果", "三星", "OPPO", "vivo", "联想", "戴尔", "华硕", "索尼",
        "罗技", "雷蛇", "飞利浦", "佳能", "尼康", "惠普", "荣耀", "一加", "realme", "科大讯飞",
    ],
    "服饰": [
        "优衣库", "海澜之家", "ZARA", "UR", "太平鸟", "森马", "美特斯邦威", "李宁", "安踏", "特步",
        "鸿星尔克", "波司登", "七匹狼", "劲霸", "雅戈尔", "报喜鸟", "红豆", "恒源祥", "南极人", "俞兆林",
    ],
    "美妆": [
        "兰蔻", "雅诗兰黛", "珀莱雅", "MAC", "花西子", "完美日记", "欧莱雅", "SK-II", "资生堂", "雪花秀",
        "百雀羚", "自然堂", "薇诺娜", "玉兰油", "赫莲娜", "科颜氏", "倩碧", "娇兰", "Dior", "香奈儿",
    ],
    "食品": [
        "三只松鼠", "良品铺子", "蒙牛", "伊利", "百草味", "来伊份", "旺旺", "达利园", "徐福记", "雀巢",
        "德芙", "费列罗", "洽洽", "卫龙", "周黑鸭", "光明", "君乐宝", "安慕希", "特仑苏", "奥利奥",
    ],
    "家居": [
        "宜家", "网易严选", "小米有品", "名创优品", "无印良品", "全友家居", "顾家家居", "林氏木业", "源氏木语", "芝华仕",
        "苏泊尔", "九阳", "美的", "格力", "公牛", "欧普照明", "水星家纺", "罗莱", "富安娜", "双立人",
    ],
    "奢侈品": [
        "路易威登", "古驰", "香奈儿", "迪奥", "爱马仕", "普拉达", "巴黎世家", "圣罗兰", "博柏利", "万宝龙",
        "卡地亚", "宝格丽", "蒂芙尼", "劳力士", "欧米茄", "泰格豪雅", "范思哲", "菲拉格慕", "葆蝶家", "罗意威",
    ],
    "母婴": [
        "好孩子", "贝亲", "帮宝适", "妙而舒", "飞鹤", "爱他美", "美赞臣", "惠氏", "新安怡", "可优比",
        "babycare", "英氏", "全棉时代", "十月结晶", "嫚熙", "巴拉巴拉", "戴维贝拉", "小白熊", "布朗博士", "世喜",
    ],
    "运动户外": [
        "耐克", "阿迪达斯", "安踏", "李宁", "迪卡侬", "始祖鸟", "北面", "哥伦比亚", "探路者", "骆驼",
        "斯凯奇", "亚瑟士", "彪马", "匹克", "佳明", "Keep", "迈金", "喜德盛", "永久", "捷安特",
    ],
}

PRODUCT_WORDS = {
    "3C数码": [
        "智能手机", "蓝牙耳机", "机械键盘", "平板电脑", "智能手表", "笔记本电脑", "移动电源", "数据线",
        "无线鼠标", "显示器", "固态硬盘", "路由器", "摄像头", "音箱", "充电器", "手机壳", "钢化膜", "U盘", "打印机", "扩展坞",
    ],
    "服饰": [
        "休闲衬衫", "牛仔裤", "羽绒服", "运动鞋", "连衣裙", "T恤", "卫衣", "风衣", "西装外套", "针织衫",
        "休闲裤", "短裤", "半身裙", "棒球帽", "围巾", "皮带", "袜子", "运动套装", "Polo衫", "棉服",
    ],
    "美妆": [
        "精华液", "口红", "粉底液", "防晒霜", "眼影盘", "眉笔", "卸妆水", "面膜", "乳液", "面霜",
        "洗面奶", "眼线笔", "腮红", "隔离霜", "气垫BB", "散粉", "化妆刷", "香水", "护手霜", "润唇膏",
    ],
    "食品": [
        "坚果礼盒", "纯牛奶", "牛肉干", "饼干", "巧克力", "薯片", "方便面", "酸辣粉", "螺蛳粉", "自热火锅",
        "茶叶", "咖啡", "蜂蜜", "红枣", "枸杞", "肉松饼", "蛋黄酥", "酸奶", "果冻", "海苔",
    ],
    "家居": [
        "收纳盒", "台灯", "四件套", "保温杯", "抱枕", "地毯", "窗帘", "置物架", "拖鞋", "浴巾",
        "餐具套装", "保温壶", "晾衣架", "垃圾桶", "化妆镜", "香薰蜡烛", "衣架", "扫把套装", "保鲜盒", "瑜伽垫",
    ],
    "奢侈品": [
        "手提包", "链条包", "托特包", "长款钱包", "真丝围巾", "太阳镜", "机械腕表", "香水礼盒", "皮带", "胸针",
        "钻石项链", "珍珠耳饰", "羊绒披肩", "旅行箱", "商务钢笔", "高定口红", "男士手包", "卡包", "腕表礼盒", "皮革钥匙扣",
    ],
    "母婴": [
        "纸尿裤", "婴儿奶粉", "奶瓶", "婴儿推车", "安全座椅", "恒温水壶", "婴儿湿巾", "宝宝面霜", "辅食机", "吸奶器",
        "孕妇枕", "婴儿连体衣", "学步鞋", "儿童餐椅", "安抚奶嘴", "隔尿垫", "爬行垫", "儿童保温杯", "洗护套装", "婴儿床",
    ],
    "运动户外": [
        "跑步鞋", "瑜伽垫", "冲锋衣", "登山包", "筋膜枪", "运动手表", "骑行头盔", "露营帐篷", "羽毛球拍", "健身哑铃",
        "速干T恤", "防晒衣", "滑雪服", "保温水壶", "折叠椅", "户外电源", "公路自行车", "运动护膝", "游泳镜", "徒步鞋",
    ],
}

# 规格后缀（随机拼接，让名称更真实）
SPEC_SUFFIXES = {
    "3C数码": [
        "{size}英寸", "{ram}GB+{storage}GB", "Type-C接口", "蓝牙5.3", "10000mAh", "2K高清",
        "120Hz高刷", "WiFi6", "IP68防水", "主动降噪", "机械轴体", "无线充电", "4K录制",
    ],
    "服饰": [
        "{size}码", "S-XL可选", "纯棉面料", "加绒加厚", "透气速干", "弹力修身", "宽松版型",
        "潮流印花", "复古风格", "商务休闲", "韩版", "日系", "欧美风",
    ],
    "美妆": [
        "{size}ml", "{size}g", "SPF50+", "哑光款", "滋润型", "控油款", "持久不脱妆",
        "敏感肌可用", "养肤配方", "自然色号", "防水防汗", "礼盒装",
    ],
    "食品": [
        "{size}g", "{size}ml", "{size}枚装", "原味", "麻辣味", "五香味", "独立小包装",
        "年货礼盒", "即食便携", "0添加", "高蛋白", "低脂", "无糖",
    ],
    "家居": [
        "{size}cm", "{size}件套", "北欧风", "简约现代", "ins风", "轻奢款", "大容量",
        "可折叠", "免打孔", "防滑", "防水", "加厚款", "静音设计",
    ],
    "奢侈品": [
        "经典款", "限量款", "小号", "中号", "大号", "礼盒装", "进口皮革", "18K金", "机械机芯", "高定系列",
    ],
    "母婴": [
        "NB码", "S码", "M码", "L码", "{size}片装", "{size}ml", "新生儿适用", "敏感肌适用", "礼盒装", "可折叠",
    ],
    "运动户外": [
        "{size}码", "{size}L", "专业版", "轻量款", "防水透气", "速干", "碳纤维", "长续航", "四季款", "旗舰款",
    ],
}

# 描述模板（每个类目 3 套）
DESC_TEMPLATES = {
    "3C数码": [
        (
            "【品牌】{brand}\n"
            "【型号】{brand} {product} 2024款\n"
            "【规格】{spec}\n"
            "【材质】高品质工程塑料 / 金属机身\n"
            "【适用场景】办公学习 / 影音娱乐 / 日常通勤\n"
            "【售后】全国联保 1年 / 7天无理由退换"
        ),
        (
            "【品牌】{brand}\n"
            "【产品】{product} 旗舰版\n"
            "【参数】{spec}\n"
            "【亮点】高性能处理器 / 长续航 / 轻薄便携\n"
            "【包装清单】主机 ×1、充电器 ×1、说明书 ×1、保修卡 ×1\n"
            "【售后】30天包换 / 1年保修 / 终身技术支持"
        ),
        (
            "【品牌】{brand}\n"
            "【品名】{brand} {product}\n"
            "【配置】{spec}\n"
            "【特色功能】快速充电 / 智能互联 / 多设备协同\n"
            "【适用人群】学生 / 上班族 / 数码爱好者\n"
            "【售后保障】官方正品 / 全国联保 / 售后无忧"
        ),
    ],
    "服饰": [
        (
            "【品牌】{brand}\n"
            "【品名】{brand} {product}\n"
            "【尺码】{spec}\n"
            "【面料】优质面料，柔软亲肤，透气舒适\n"
            "【版型】修身剪裁，显瘦百搭，适合日常通勤与休闲穿搭\n"
            "【洗涤建议】建议手洗或机洗轻柔模式，不可漂白\n"
            "【售后】7天无理由退换 / 质量问题包运费"
        ),
        (
            "【品牌】{brand}\n"
            "【款式】{product} {spec}\n"
            "【材质】高品质面料，手感细腻，不易起球\n"
            "【设计亮点】简约大方 / 经典百搭 / 细节精致\n"
            "【适用季节】四季通用\n"
            "【售后】支持7天无理由退换货"
        ),
        (
            "【品牌】{brand}\n"
            "【商品】{brand} {product}\n"
            "【规格】{spec}\n"
            "【面料成分】优质混纺面料，透气不闷汗\n"
            "【风格】时尚潮流 / 休闲百搭 / 气质优雅\n"
            "【温馨提示】深色衣物建议首次单独洗涤\n"
            "【售后】品质保证 / 不满意包退换"
        ),
    ],
    "美妆": [
        (
            "【品牌】{brand}\n"
            "【品名】{brand} {product}\n"
            "【规格】{spec}\n"
            "【功效】深层滋养 / 修护肌肤 / 提亮肤色\n"
            "【适用肤质】所有肤质，敏感肌可用\n"
            "【使用方法】每日早晚洁面后取适量涂抹于面部，轻轻按摩至吸收\n"
            "【保质期】3年（开封后建议12个月内使用完毕）"
        ),
        (
            "【品牌】{brand}\n"
            "【产品】{product} {spec}\n"
            "【核心成分】烟酰胺 / 透明质酸 / 维生素E\n"
            "【功效】补水保湿 / 紧致抗皱 / 焕亮肤色\n"
            "【适用人群】所有肤质，尤其适合干燥缺水肌肤\n"
            "【售后】官方正品保证 / 过敏包退"
        ),
        (
            "【品牌】{brand}\n"
            "【名称】{brand} {product}\n"
            "【净含量】{spec}\n"
            "【产品特点】清爽不油腻 / 快速吸收 / 温和不刺激\n"
            "【使用步骤】洁面 → 爽肤水 → 本品 → 乳液/面霜\n"
            "【储存方式】避光阴凉处保存\n"
            "【售后】正品保障 / 7天无理由退换"
        ),
    ],
    "食品": [
        (
            "【品牌】{brand}\n"
            "【品名】{brand} {product}\n"
            "【净含量】{spec}\n"
            "【配料表】精选优质原料，传统工艺制作\n"
            "【口味】经典原味，口感醇正\n"
            "【储存条件】阴凉干燥处保存，避免阳光直射\n"
            "【保质期】12个月\n"
            "【售后】包装破损包赔 / 质量问题包退换"
        ),
        (
            "【品牌】{brand}\n"
            "【商品】{product} {spec}\n"
            "【特点】精选原料 / 独立小包装 / 开袋即食\n"
            "【适用场景】办公室零食 / 家庭聚会 / 节日送礼\n"
            "【生产日期】见包装封口处\n"
            "【售后保障】食品类不支持7天无理由退换，质量问题除外"
        ),
        (
            "【品牌】{brand}\n"
            "【名称】{brand} {product}\n"
            "【规格】{spec}\n"
            "【产品特色】真材实料 / 口感丰富 / 营养健康\n"
            "【食用建议】开袋即食，搭配饮品更佳\n"
            "【储存方式】常温避光保存\n"
            "【售后】破损包退 / 享品质保障"
        ),
    ],
    "家居": [
        (
            "【品牌】{brand}\n"
            "【品名】{brand} {product}\n"
            "【规格】{spec}\n"
            "【材质】环保材料，安全无毒，经久耐用\n"
            "【风格】简约现代，百搭家居装修\n"
            "【适用空间】卧室 / 客厅 / 厨房 / 浴室\n"
            "【售后】30天质保 / 7天无理由退换"
        ),
        (
            "【品牌】{brand}\n"
            "【商品】{product} {spec}\n"
            "【材质工艺】优质选材，精细做工，手感舒适\n"
            "【设计亮点】实用与美观兼顾 / 节省空间 / 多功能\n"
            "【清洁保养】湿布擦拭即可，方便打理\n"
            "【售后】品质保证 / 不满意退换"
        ),
        (
            "【品牌】{brand}\n"
            "【名称】{brand} {product}\n"
            "【尺寸】{spec}\n"
            "【材质】高品质材料，安全环保无异味\n"
            "【适用场景】居家收纳 / 桌面整理 / 日常使用\n"
            "【温馨提示】人工测量可能存在1-2cm误差\n"
            "【售后】7天无理由退换 / 品质问题包运费"
        ),
    ],
}

fake = Faker("zh_CN")
random.seed(42)
Faker.seed(42)


async def _rebuild_product_embeddings_async() -> int:
    from app.db.session import AsyncSessionLocal  # type: ignore
    from app.services.recommend import product_embedding  # type: ignore

    async with AsyncSessionLocal() as session:
        return await product_embedding.rebuild_all(db=session)


def _rebuild_product_embeddings() -> None:
    rebuilt_count = asyncio.run(_rebuild_product_embeddings_async())
    print(f"→ 已同步 {rebuilt_count} 条商品向量。")


def _gen_spec(category: str) -> str:
    """生成类目相关规格。"""
    spec_tpl = random.choice(SPEC_SUFFIXES[category])
    size_val = random.randint(10, 55) if "英寸" in spec_tpl or "cm" in spec_tpl or "码" in spec_tpl else random.randint(30, 500)
    ram_val = random.choice([4, 6, 8, 12, 16])
    storage_val = random.choice([64, 128, 256, 512, 1024])
    return spec_tpl.format(size=size_val, ram=ram_val, storage=storage_val)


def _gen_product_name(category: str, brand: str, product: str, spec: str) -> str:
    """生成类目相关、真实感强的商品名称，如 '华为 平板电脑 12.6英寸'。"""
    return f"{brand} {product} {spec}"


def _gen_product_desc(category: str, brand: str, product: str, spec: str) -> str:
    """生成结构化商品描述，填充品牌/产品名/规格。"""
    if category not in DESC_TEMPLATES:
        return (
            f"【品牌】{brand}\n"
            f"【品名】{brand} {product}\n"
            f"【规格】{spec}\n"
            f"【类目】{category}\n"
            "【特点】覆盖入门到高端价位，适合多场景选购\n"
            "【售后】官方正品 / 质量问题支持售后处理"
        )
    tpl = random.choice(DESC_TEMPLATES[category])
    return tpl.format(brand=brand, product=product, spec=spec)


def _gen_product_record(category: str) -> dict:
    """生成单条自洽商品数据，确保名称和描述使用同一品牌/品类/规格。"""
    brand = random.choice(BRANDS[category])
    product = random.choice(PRODUCT_WORDS[category])
    spec = _gen_spec(category)
    return {
        "brand": brand,
        "product": product,
        "spec": spec,
        "name": _gen_product_name(category, brand, product, spec),
        "description": _gen_product_desc(category, brand, product, spec),
    }


def _price_for_product(category: str, product: str, tier: str) -> float:
    ranges = PRODUCT_PRICE_RANGES.get(product, {})
    low, high = ranges.get(tier, CATEGORY_PRICE_TIERS.get(category, PRICE_TIERS)[tier])
    return round(random.uniform(low, high), 2)


def _build_product_catalog() -> list[dict]:
    rows: list[dict] = []
    tiers = list(PRICE_TIERS)
    for category in CATEGORIES:
        anchor_rows: list[dict] = []
        filler_rows: list[dict] = []
        product_words = PRODUCT_WORDS[category]

        for product in product_words:
            brand_count = 8 if product in ANCHOR_PRODUCTS.get(category, []) else 4
            brands = random.sample(BRANDS[category], k=min(brand_count, len(BRANDS[category])))
            for brand in brands:
                for tier in tiers:
                    spec = _gen_spec(category)
                    row = {
                        "category": category,
                        "brand": brand,
                        "product": product,
                        "spec": spec,
                        "tier": tier,
                        "name": _gen_product_name(category, brand, product, spec),
                        "description": _gen_product_desc(category, brand, product, spec),
                        "price": _price_for_product(category, product, tier),
                    }
                    if product in ANCHOR_PRODUCTS.get(category, []):
                        anchor_rows.append(row)
                    else:
                        filler_rows.append(row)

        random.shuffle(filler_rows)
        rows.extend((anchor_rows + filler_rows)[:PRODUCTS_PER_CATEGORY])
    return rows


def _build_tracks(carrier: str, status: str, created_at: datetime) -> list[dict]:
    """根据订单状态派生 1~4 个物流轨迹节点。"""
    if status not in ("已发货", "已完成"):
        return []
    nodes = [
        {
            "time": created_at.isoformat(),
            "status": "已揽件",
            "location": f"{carrier}揽收点",
        },
        {
            "time": (created_at + timedelta(hours=8)).isoformat(),
            "status": "运输中",
            "location": fake.city(),
        },
    ]
    if status == "已完成":
        nodes.append(
            {
                "time": (created_at + timedelta(days=2)).isoformat(),
                "status": "派送中",
                "location": fake.city() + "派送点",
            }
        )
        nodes.append(
            {
                "time": (created_at + timedelta(days=2, hours=4)).isoformat(),
                "status": "已签收",
                "location": "用户已签收",
            }
        )
    return nodes


def _weighted_choice(weighted: list[tuple[str, int]]) -> str:
    pool = [v for v, w in weighted for _ in range(w)]
    return random.choice(pool)


def seed():
    conn = psycopg2.connect(DSN)
    conn.autocommit = True
    cur = conn.cursor()

    # 幂等：先清表（按外键依赖倒序），CASCADE 保险
    print("→ 清空旧数据 ...")
    cur.execute(
        "TRUNCATE TABLE tickets, shipments, order_items, orders, products, users "
        "RESTART IDENTITY CASCADE"
    )

    # 用户：100 个，唯一手机号
    print("→ 写入 100 用户 ...")
    user_ids = []
    seen_phones = set()
    while len(user_ids) < 100:
        phone = f"138{random.randint(10000000, 99999999)}"
        if phone in seen_phones:
            continue
        seen_phones.add(phone)
        cur.execute(
            "INSERT INTO users (phone, name, email) VALUES (%s, %s, %s) RETURNING id",
            (phone, fake.name(), fake.email()),
        )
        user_ids.append(cur.fetchone()[0])

    # 商品：多类目、多品牌、多价格层级，类目均衡
    catalog = _build_product_catalog()
    print(f"→ 写入 {len(catalog)} 商品（{len(CATEGORIES)} 类目各 {PRODUCTS_PER_CATEGORY}） ...")
    product_ids = []
    product_prices: dict[int, float] = {}
    product_names: dict[int, str] = {}
    for product_record in catalog:
        cur.execute(
            "INSERT INTO products "
            "(name, category, price, stock, sales_count, description, image_url) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (
                product_record["name"],
                product_record["category"],
                product_record["price"],
                random.randint(0, 1000),
                random.randint(0, 5000),
                product_record["description"],
                f"https://placehold.co/300x300/EEE/999?text={product_record['category']}",
            ),
        )
        pid = cur.fetchone()[0]
        product_ids.append(pid)
        product_prices[pid] = float(product_record["price"])
        product_names[pid] = product_record["name"]

    # 订单 + 明细 + 物流
    print("→ 写入 2000 订单 + 明细 + 物流 ...")
    order_user_pairs: list[tuple[int, int]] = []  # (order_id, user_id) 供工单关联
    for _ in range(2000):
        uid = random.choice(user_ids)
        status = _weighted_choice(ORDER_STATUS_WEIGHTED)
        created_at = fake.date_time_between(start_date="-90d", end_date="now")
        cur.execute(
            "INSERT INTO orders (user_id, total_amount, status, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (uid, 0, status, created_at, created_at),
        )
        oid = cur.fetchone()[0]
        order_user_pairs.append((oid, uid))

        total = 0.0
        ordered_names: list[str] = []
        for _ in range(random.randint(1, 3)):
            pid = random.choice(product_ids)
            qty = random.randint(1, 3)
            price = product_prices[pid]
            total += price * qty
            ordered_names.append(product_names[pid])
            cur.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) "
                "VALUES (%s, %s, %s, %s)",
                (oid, pid, qty, price),
            )
        cur.execute("UPDATE orders SET total_amount=%s WHERE id=%s", (round(total, 2), oid))

        if status in ("已发货", "已完成"):
            carrier = random.choice(CARRIERS)
            tracking_no = f"{carrier[:2]}{random.randint(10**11, 10**12)}"
            estimated = created_at + timedelta(days=random.randint(3, 7))
            tracks = _build_tracks(carrier, status, created_at)
            cur.execute(
                "INSERT INTO shipments "
                "(order_id, tracking_no, carrier, status, estimated_delivery, tracks) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (oid, tracking_no, carrier, status, estimated, json.dumps(tracks)),
            )

    # 售后工单（关联真实订单）
    print("→ 写入 100 售后工单 ...")
    for _ in range(100):
        oid, uid = random.choice(order_user_pairs) if order_user_pairs else (None, random.choice(user_ids))
        cur.execute(
            "SELECT p.name FROM order_items oi JOIN products p ON p.id = oi.product_id "
            "WHERE oi.order_id = %s LIMIT 3",
            (oid,),
        )
        names = [row[0] for row in cur.fetchall()]
        issue = random.choice([
            "申请退货，商品不符合预期",
            "收到后发现包装破损",
            "咨询换货流程和时效",
            "申请退款并希望尽快处理",
            "投诉商品质量和客服响应",
        ])
        cur.execute(
            "INSERT INTO tickets (order_id, user_id, type, status, description, sentiment_score) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (
                oid,
                uid,
                random.choice(TICKET_TYPES),
                random.choice(TICKET_STATUS),
                f"{issue}。关联商品：{'、'.join(names) if names else '未知商品'}。",
                random.randint(1, 5),
            ),
        )

    cur.close()
    conn.close()
    _rebuild_product_embeddings()
    print("[OK] Mock 数据生成完成。")


if __name__ == "__main__":
    seed()
