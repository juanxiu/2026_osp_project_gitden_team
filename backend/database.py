"""깃든마켓 데이터 저장소.

예전 프로젝트(osp_tp)의 database.py와 같은 방식으로 Firebase Realtime Database를 쓴다.
- 연결: firebase_admin + backend/authentication/serviceAccountKey.json
- 상품: item/<상품 이름>   (상품 이름이 키라서 같은 이름은 다시 등록할 수 없다)
- 회원: user/<ID>         (로그인 담당이 이어서 쓴다)

키 파일이 없으면 같은 구조를 로컬 JSON 파일(backend/data/local_db.json)에 저장해서,
키가 없는 팀원도 서버를 바로 실행할 수 있게 한다.

item/<상품 이름> 안의 칸
  예전부터 쓰던 칸 : seller, price, addr, status, email, img_path
  이번에 추가한 칸 : addr_detail, lat, lng, description, commission, img_paths(사진 여러 장),
                     review_count, created_at
"""

import json
import os
import threading
import time

ITEM = "item"
USER = "user"
DB_URL = "https://opensw-f8acb-default-rtdb.firebaseio.com/"

# Firebase 키에 쓸 수 없는 글자
FORBIDDEN_KEY_CHARS = set(".#$[]/")


def is_valid_key(key):
    return bool(key) and not (set(key) & FORBIDDEN_KEY_CHARS)


class LocalStore:
    """Firebase와 같은 경로(item/<이름>)로 JSON 파일에 저장하는 대체 저장소."""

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


class FirebaseStore:
    """firebase_admin으로 Firebase Realtime Database에 접근한다. (예전 database.py와 같은 방식)"""

    def __init__(self, key_path, db_url=DB_URL):
        import firebase_admin  # Firebase를 쓸 때만 필요하다.
        from firebase_admin import credentials, db

        # Flask 디버그 모드에서 앱이 두 번 초기화되어도 오류가 나지 않게 한다.
        if not firebase_admin._apps:
            firebase_admin.initialize_app(credentials.Certificate(key_path), {"databaseURL": db_url})
        self.root = db.reference()

    def _ref(self, path):
        ref = self.root
        for key in path:
            ref = ref.child(key)
        return ref

    def get(self, *path):
        return self._ref(path).get()

    def set(self, value, *path):
        self._ref(path).set(value)


class DBhandler:
    def __init__(self, store):
        self.store = store

    @classmethod
    def from_config(cls, key_path, local_path):
        if os.path.exists(key_path):
            return cls(FirebaseStore(key_path))
        return cls(LocalStore(local_path))

    @property
    def backend(self):
        return "local" if isinstance(self.store, LocalStore) else "firebase"

    # ---------- 상품 ----------

    def item_duplicate_check(self, name):
        """등록 가능한 상품 이름이면 True, 이미 있으면 False"""
        return self.store.get(ITEM, name) is None

    def insert_item(self, name, data):
        """상품 저장 (Key: 상품 이름). 중복이면 False, 성공하면 True

        data는 폼 칸 이름(seller_id, address, ...)을 쓰고, 저장할 때 예전 칸 이름으로 바꾼다.
        """
        if not is_valid_key(name) or not self.item_duplicate_check(name):
            return False
        images = data.get("images") or []
        item_info = {
            # 예전부터 쓰던 칸
            "seller": data.get("seller_id"),
            "price": data.get("price"),
            "addr": data.get("address"),
            "status": data.get("status"),
            "email": data.get("email"),
            "img_path": images[0] if images else None,
            # 이번에 추가한 칸
            "addr_detail": data.get("address_detail"),
            "lat": data.get("lat"),
            "lng": data.get("lng"),
            "description": data.get("description"),
            "commission": bool(data.get("commission")),
            "img_paths": images,
            "category": data.get("category"),
            "review_count": data.get("review_count"),
            "created_at": data.get("created_at") or int(time.time() * 1000),
        }
        # Firebase는 빈 값을 저장하지 않으므로 미리 뺀다.
        item_info = {key: value for key, value in item_info.items() if value not in (None, "", [])}
        self.store.set(item_info, ITEM, name)
        return True

    def get_items(self):
        """등록된 상품 전체를 {상품 이름: 상품 정보} 형태로 반환 (없으면 빈 dict)"""
        return self.store.get(ITEM) or {}

    def get_item_byname(self, name):
        """상품 이름으로 상품 하나를 반환 (없으면 None)"""
        if not is_valid_key(name):
            return None
        return self.store.get(ITEM, name)

    # 화면에서 쓰기 좋은 모양으로 바꿔 돌려주는 함수

    def get_product(self, name):
        item = self.get_item_byname(name)
        return to_product(name, item) if isinstance(item, dict) else None

    def get_products(self):
        """최근에 등록한 상품이 먼저 오도록 정렬한다. (등록 시각이 없는 예전 상품은 뒤로)"""
        products = [to_product(name, item) for name, item in self.get_items().items() if isinstance(item, dict)]
        products.sort(key=lambda product: product.get("created_at") or 0, reverse=True)
        return products

    def count_products(self):
        return len(self.get_items())

    # ---------- 회원 ----------

    def get_user(self, id_string):
        """주어진 ID에 저장된 사용자 정보를 반환하며, 없으면 None을 반환한다."""
        return self.store.get(USER, id_string) if is_valid_key(id_string) else None


def to_product(name, item):
    """item/<이름>에 저장된 값을 템플릿에서 쓰는 이름으로 바꾼다."""
    images = item.get("img_paths") or ([item["img_path"]] if item.get("img_path") else [])
    if isinstance(images, dict):  # Firebase는 리스트를 dict로 돌려줄 때가 있다.
        images = [images[key] for key in sorted(images, key=int)]
    return {
        "id": name,
        "name": name,
        "seller_id": item.get("seller", ""),
        "price": item.get("price"),
        "address": item.get("addr", ""),
        "address_detail": item.get("addr_detail", ""),
        "lat": item.get("lat"),
        "lng": item.get("lng"),
        "status": item.get("status", ""),
        "email": item.get("email", ""),
        "description": item.get("description", ""),
        "commission": bool(item.get("commission")),
        "images": [image for image in images if image],
        "category": item.get("category", ""),
        "review_count": item.get("review_count") or 0,
        "created_at": item.get("created_at"),
    }
