"""깃든마켓 데이터 저장소.

DBhandler는 Firebase Realtime Database에 상품을 읽고 쓴다.
backend/authentication/firebase_auth.json이 없으면 같은 구조를 로컬 JSON 파일(backend/data/local_db.json)에
저장해서, Firebase 키가 없는 팀원도 서버를 바로 실행할 수 있게 한다.

저장 구조 (Firebase 콘솔에서 보이는 모양)
products/
  <product_id>/
    name, seller_id, price, category, status, description, commission,
    address, address_detail, lat, lng, images[], review_count, created_at
"""

import json
import os
import threading
import time
import uuid

PRODUCTS = "products"


class LocalStore:
    """Firebase와 같은 경로 규칙(products/<id>)으로 JSON 파일에 저장하는 대체 저장소."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            self._write({})

    def _read(self):
        with open(self.path, encoding="utf-8") as file:
            return json.load(file)

    def _write(self, data):
        temp_path = f"{self.path}.tmp"
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
        os.replace(temp_path, self.path)

    def get(self, *path):
        with self.lock:
            node = self._read()
        for key in path:
            if not isinstance(node, dict) or key not in node:
                return None
            node = node[key]
        return node

    def set(self, value, *path):
        with self.lock:
            data = self._read()
            node = data
            for key in path[:-1]:
                node = node.setdefault(key, {})
            node[path[-1]] = value
            self._write(data)

    def push(self, value, *path):
        # Firebase push 키처럼 시간순으로 정렬되는 키를 만든다.
        key = f"-{int(time.time() * 1000):013d}{uuid.uuid4().hex[:6]}"
        self.set(value, *path, key)
        return key


class FirebaseStore:
    """pyrebase로 Firebase Realtime Database에 접근한다."""

    def __init__(self, config):
        import pyrebase  # Firebase를 쓸 때만 필요하다.

        self.db = pyrebase.initialize_app(config).database()

    def _ref(self, path):
        ref = self.db
        for key in path:
            ref = ref.child(key)
        return ref

    def get(self, *path):
        value = self._ref(path).get().val()
        return _plain(value)

    def set(self, value, *path):
        self._ref(path).set(value)

    def push(self, value, *path):
        return self._ref(path).push(value)["name"]


def _plain(value):
    """pyrebase가 돌려주는 OrderedDict를 보통 dict로 바꾼다."""
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


class DBhandler:
    def __init__(self, store):
        self.store = store

    @classmethod
    def from_config(cls, config_path, local_path):
        if os.path.exists(config_path):
            with open(config_path, encoding="utf-8") as file:
                return cls(FirebaseStore(json.load(file)))
        return cls(LocalStore(local_path))

    @property
    def backend(self):
        return "firebase" if isinstance(self.store, FirebaseStore) else "local"

    # ---------- 상품 ----------

    def insert_product(self, product, product_id=None):
        """상품을 저장하고 id를 돌려준다. id가 없으면 Firebase push 키를 쓴다."""
        data = {key: value for key, value in product.items() if value not in (None, "")}
        data.setdefault("created_at", int(time.time() * 1000))
        if product_id:
            self.store.set(data, PRODUCTS, product_id)
            return product_id
        return self.store.push(data, PRODUCTS)

    def get_product(self, product_id):
        if not product_id or "/" in product_id or product_id.startswith("."):
            return None
        data = self.store.get(PRODUCTS, product_id)
        return _with_id(product_id, data) if isinstance(data, dict) else None

    def get_products(self):
        """최근에 등록한 상품이 먼저 오도록 정렬해서 돌려준다."""
        data = self.store.get(PRODUCTS) or {}
        products = [_with_id(key, value) for key, value in data.items() if isinstance(value, dict)]
        products.sort(key=lambda item: item.get("created_at", 0), reverse=True)
        return products

    def count_products(self):
        return len(self.store.get(PRODUCTS) or {})


def _with_id(product_id, data):
    product = dict(data)
    product["id"] = product_id
    images = product.get("images") or []
    if isinstance(images, dict):  # Firebase는 비어 있는 칸이 있으면 리스트를 dict로 돌려준다.
        images = [images[key] for key in sorted(images, key=int)]
    product["images"] = [image for image in images if image]
    product["commission"] = bool(product.get("commission"))
    return product
