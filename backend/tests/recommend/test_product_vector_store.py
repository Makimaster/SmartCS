import pytest

from app.models.product import Product
from app.services.recommend import product_embedding


class FakeMilvusClient:
    def __init__(self):
        self.collections = set()
        self.insert_calls = []
        self.search_calls = []

    def has_collection(self, collection_name):
        return collection_name in self.collections

    def prepare_index_params(self):
        return FakeIndexParams()

    def create_collection(self, collection_name, schema):
        self.collections.add(collection_name)
        self.created_schema = schema

    def create_index(self, collection_name, index_params):
        self.created_index = (collection_name, index_params)

    def load_collection(self, collection_name):
        self.loaded_collection = collection_name

    def insert(self, collection_name, data):
        self.insert_calls.append((collection_name, data))

    def delete(self, collection_name, filter):
        self.delete_call = (collection_name, filter)

    def search(self, **kwargs):
        self.search_calls.append(kwargs)
        return [
            [
                {
                    "id": 1,
                    "distance": 0.88,
                    "entity": {
                        "product_id": 1,
                        "name": "向量商品",
                        "category": "礼品",
                        "price": 99.0,
                        "description": "适合送礼",
                        "image_url": "https://example.com/1.png",
                        "sales_count": 10,
                        "stock": 8,
                    },
                }
            ]
        ]


class FakeIndexParams:
    def __init__(self):
        self.indexes = []

    def add_index(self, **kwargs):
        self.indexes.append(kwargs)


class FakeScalarResult:
    def __init__(self, items):
        self.items = items

    def all(self):
        return self.items


class FakeResult:
    def __init__(self, items):
        self.items = items

    def scalar_one_or_none(self):
        return self.items[0] if self.items else None

    def scalars(self):
        return FakeScalarResult(self.items)


class FakeSession:
    def __init__(self, items):
        self.items = items

    async def execute(self, statement):
        return FakeResult(self.items)


def _product(product_id=1):
    return Product(
        id=product_id,
        name="香薰蜡烛",
        category="礼品",
        price=99.0,
        stock=8,
        sales_count=10,
        description="适合生日送礼",
        image_url="https://example.com/1.png",
    )


@pytest.mark.asyncio
async def test_init_product_collection_creates_product_embeddings(monkeypatch):
    client = FakeMilvusClient()
    monkeypatch.setattr(product_embedding, "_get_client", lambda: client)

    await product_embedding.init_product_collection()

    assert product_embedding.COLLECTION_NAME in client.collections
    assert client.loaded_collection == product_embedding.COLLECTION_NAME


@pytest.mark.asyncio
async def test_sync_product_reads_real_product_and_inserts_vector(monkeypatch):
    client = FakeMilvusClient()
    db = FakeSession([_product()])
    async def fake_embed_dense(texts):
        return [[0.1] * 1024]

    monkeypatch.setattr(product_embedding, "_get_client", lambda: client)
    monkeypatch.setattr(product_embedding.embedding, "embed_dense", fake_embed_dense)

    synced = await product_embedding.sync_product(1, db=db)

    assert synced is True
    collection_name, rows = client.insert_calls[0]
    assert collection_name == product_embedding.COLLECTION_NAME
    assert rows[0]["product_id"] == 1
    assert rows[0]["dense_vector"] == [0.1] * 1024


@pytest.mark.asyncio
async def test_delete_product_removes_vector(monkeypatch):
    client = FakeMilvusClient()
    client.collections.add(product_embedding.COLLECTION_NAME)

    monkeypatch.setattr(product_embedding, "_get_client", lambda: client)

    deleted = await product_embedding.delete_product(1)

    assert deleted is True
    assert client.delete_call == (
        product_embedding.COLLECTION_NAME,
        f"{product_embedding.FIELD_PRODUCT_ID} == 1",
    )


@pytest.mark.asyncio
async def test_search_products_uses_product_collection(monkeypatch):
    client = FakeMilvusClient()
    async def fake_embed_dense(texts):
        return [[0.2] * 1024]

    monkeypatch.setattr(product_embedding, "_get_client", lambda: client)
    monkeypatch.setattr(product_embedding.embedding, "embed_dense", fake_embed_dense)

    products = await product_embedding.search_products("送礼", limit=3, category="礼品")

    assert products[0].product_id == 1
    assert products[0].stock == 8
    assert client.search_calls[0]["collection_name"] == product_embedding.COLLECTION_NAME
    assert client.search_calls[0]["search_params"]["metric_type"] == "COSINE"


@pytest.mark.asyncio
async def test_search_products_keeps_legacy_hits_without_stock(monkeypatch):
    class LegacyClient(FakeMilvusClient):
        def search(self, **kwargs):
            self.search_calls.append(kwargs)
            return [[{
                "id": 2,
                "distance": 0.8,
                "entity": {
                    "product_id": 2,
                    "name": "旧向量商品",
                    "category": "礼品",
                    "price": 88.0,
                    "description": "旧 collection 未写入库存字段",
                    "image_url": "",
                    "sales_count": 1,
                },
            }]]

    client = LegacyClient()

    async def fake_embed_dense(texts):
        return [[0.2] * 1024]

    monkeypatch.setattr(product_embedding, "_get_client", lambda: client)
    monkeypatch.setattr(product_embedding.embedding, "embed_dense", fake_embed_dense)

    products = await product_embedding.search_products("送礼", limit=3)

    assert [product.product_id for product in products] == [2]
    assert products[0].stock is None


@pytest.mark.asyncio
async def test_search_products_retries_legacy_schema_without_stock_field(monkeypatch):
    class LegacySchemaClient(FakeMilvusClient):
        def search(self, **kwargs):
            self.search_calls.append(kwargs)
            if product_embedding.FIELD_STOCK in kwargs.get("output_fields", []):
                raise ValueError("field stock does not exist")
            return [[{
                "id": 3,
                "distance": 0.7,
                "entity": {
                    "product_id": 3,
                    "name": "旧 schema 商品",
                    "category": "礼品",
                    "price": 66.0,
                    "description": "旧 collection schema 未包含库存字段",
                    "image_url": "",
                    "sales_count": 1,
                },
            }]]

    client = LegacySchemaClient()

    async def fake_embed_dense(texts):
        return [[0.2] * 1024]

    monkeypatch.setattr(product_embedding, "_get_client", lambda: client)
    monkeypatch.setattr(product_embedding.embedding, "embed_dense", fake_embed_dense)

    products = await product_embedding.search_products("送礼", limit=3)

    assert [product.product_id for product in products] == [3]
    assert products[0].stock is None
    assert len(client.search_calls) == 2
    assert product_embedding.FIELD_STOCK in client.search_calls[0]["output_fields"]
    assert product_embedding.FIELD_STOCK not in client.search_calls[1]["output_fields"]


@pytest.mark.asyncio
async def test_search_products_returns_empty_when_embedding_unavailable(monkeypatch):
    async def fake_embed_dense(texts):
        raise ValueError("missing key")
    async def fake_init_product_collection():
        return None

    monkeypatch.setattr(product_embedding, "init_product_collection", fake_init_product_collection)
    monkeypatch.setattr(product_embedding.embedding, "embed_dense", fake_embed_dense)

    products = await product_embedding.search_products("送礼", limit=3)

    assert products == []
