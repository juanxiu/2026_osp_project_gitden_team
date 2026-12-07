"""
리뷰 파트 Firebase 연결

팀 공통 database.py와 따로 둔 리뷰 전용 파일
- 리뷰 저장 위치:   review/<push로 자동 생성된 ID>
- 뽑기권 저장 위치: user/<아이디>/roulette_tickets   (룰렛 파트와 같이 쓰는 값, 리뷰를 쓰면 +1)
- 상품 정보 위치:   item/<상품 이름>                  (상품 파트가 저장한 값을 읽기만 함)
- 리뷰 사진 위치:   item_images/<사진 ID>             (상품 사진과 같은 곳, 줄인 JPEG의 base64 문자열)

상품은 상품 파트(feat/product-backend)와 같이 "상품 이름"으로 구분한다.
예전 화면에서 쓰던 영문 ID(linen 등)로 들어와도 상품 이름으로 바꿔서 처리한다.
"""
import re

from database import TICKET_FIELD, database_root

# Firebase 키에 쓸 수 없는 글자: . $ # [ ] /
_SAFE_KEY = re.compile(r"^[^.$#\[\]/]+$")

# 상품이 아직 DB(item/<상품 이름>)에 없을 때 쓰는 예시 작품
# 상품 파트의 seed_products.py와 같은 작품이고, DB에 같은 이름의 상품이 있으면 DB 값을 먼저 씀.
SAMPLE_PRODUCTS = {
    "뜨개 꽃 키링": {"legacy_id": "flower-keyring", "seller": "ewha_creator02", "price": 8000, "category": "키링", "img_path": "static/images/product_1.jpeg"},
    "린넨 스트링 파우치": {"legacy_id": "linen", "seller": "linen_sori", "price": 16000, "category": "파우치", "img_path": "static/images/product-list/linen.png"},
    "백유 미니 화병": {"legacy_id": "vase", "seller": "clay_onu", "price": 15000, "category": "도자기", "img_path": "static/images/product-list/vase.png"},
    "책장 그림 책갈피": {"legacy_id": "bookmark", "seller": "paper_momo", "price": 4500, "category": "문구", "img_path": "static/images/product-list/bookmark.png"},
    "식물 드로잉 엽서": {"legacy_id": "postcard", "seller": "slow_post", "price": 6000, "category": "문구", "img_path": "static/images/product-list/postcard.png"},
    "뜨개 해바라기 키링": {"legacy_id": "sunflower", "seller": "thread_sun", "price": 12000, "category": "키링", "img_path": "static/images/product-list/sunflower.png"},
    "청록 비즈 팔찌": {"legacy_id": "beads", "seller": "maker_bora", "price": 9000, "category": "액세서리", "img_path": "static/images/product-list/beads.png"},
}
# 영문 ID → 상품 이름 (상품 파트의 LEGACY_IDS와 같은 값)
LEGACY_IDS = {info["legacy_id"]: name for name, info in SAMPLE_PRODUCTS.items()}


def is_safe_key(value):
    """주소로 들어온 값을 Firebase 경로에 넣어도 되는지 확인"""
    return isinstance(value, str) and bool(_SAFE_KEY.match(value))


def product_key(value):
    """주소의 ?product= 값을 상품 이름으로 바꿈 (linen → 린넨 스트링 파우치, 이름은 그대로)"""
    value = (value or "").strip()
    return LEGACY_IDS.get(value, value)


def legacy_id(name):
    """상품 이름 → 예전 영문 ID (없으면 이름 그대로)"""
    return SAMPLE_PRODUCTS.get(name, {}).get("legacy_id", name)


def format_price(price):
    """8000 → "8,000원" (이미 글자로 저장된 가격은 그대로)"""
    if isinstance(price, (int, float)):
        return f"{int(price):,}원"
    if isinstance(price, str) and price.isdigit():
        return f"{int(price):,}원"
    return price or ""


class ReviewDB:
    def __init__(self):
        self.root = database_root()

    # ---------- 리뷰 ----------
    def insert_review(self, data):
        """리뷰 하나를 저장하고 자동 생성된 리뷰 ID를 돌려줌"""
        return self.root.child("review").push(data).key

    def get_reviews(self, product_name=None):
        """[(리뷰 ID, 리뷰 정보), ...]를 최신순으로 돌려줌. 상품 이름을 주면 그 작품 리뷰만.
        예전에 영문 ID(linen 등)로 저장된 리뷰도 같은 작품으로 함께 보여 줌."""
        reviews = self.root.child("review").get() or {}
        names = None if product_name is None else {product_name, legacy_id(product_name)}
        result = [
            (review_id, review)
            for review_id, review in reviews.items()
            if isinstance(review, dict) and (names is None or review.get("product_id") in names)
        ]
        result.sort(key=lambda item: item[1].get("created_at", ""), reverse=True)
        return result

    def get_review(self, review_id):
        """리뷰 하나를 돌려줌. 없거나 잘못된 ID면 None."""
        if not is_safe_key(review_id):
            return None
        review = self.root.child("review").child(review_id).get()
        return review if isinstance(review, dict) else None

    def update_review_photos(self, review_id, paths):
        """리뷰의 사진 주소만 바꿈 (예전 사진을 item_images로 옮길 때, routes/review_migrate.py)"""
        if not is_safe_key(review_id):
            return False
        self.root.child("review").child(review_id).update({"img_paths": paths})
        return True

    # ---------- 리뷰 사진 ----------
    # 상품 사진과 같은 item_images/<사진 ID>에 줄인 JPEG의 base64 문자열로 저장
    # (리뷰와 따로 두어서 리뷰 목록을 읽을 때 사진까지 내려받지 않음.
    #  사진은 상품 파트의 /static/item-images/<사진 ID>.jpg 주소가 보여 줌)
    def insert_item_images(self, images):
        if images:
            self.root.child("item_images").update(images)

    def delete_item_images(self, image_ids):
        if image_ids:
            self.root.child("item_images").update({image_id: None for image_id in image_ids})

    def toggle_helpful(self, review_id, user_id):
        """도움돼요를 누르면 추가, 다시 누르면 취소. 누른 상태면 True를 돌려줌."""
        if not (is_safe_key(review_id) and is_safe_key(user_id)):
            return False
        ref = self.root.child("review").child(review_id).child("helpful_users").child(user_id)
        if ref.get():
            ref.delete()
            return False
        ref.set(True)
        return True

    # ---------- 뽑기권 (리뷰 미션 보상) ----------
    def give_ticket(self, user_id, amount=1):
        """리뷰를 쓰면 룰렛 뽑기권을 amount장 더함. 룰렛 파트가 같은 값을 읽고 차감함."""
        if not is_safe_key(user_id):
            return None

        def add(current):
            return (current if type(current) is int and current > 0 else 0) + amount

        return self.root.child("user").child(user_id).child(TICKET_FIELD).transaction(add)

    # ---------- 상품 (읽기만) ----------
    def get_product(self, name):
        """리뷰 화면에 보여 줄 상품 정보. 없는 상품이면 None.
        상품 파트가 item/<상품 이름>에 저장한 칸(seller, price, category, img_path, img_paths)을 읽음."""
        if not is_safe_key(name):
            return None
        item = self.root.child("item").child(name).get()
        if not isinstance(item, dict):
            item = SAMPLE_PRODUCTS.get(name)
        if not isinstance(item, dict):
            return None
        images = item.get("img_paths") or ([item["img_path"]] if item.get("img_path") else [])
        if isinstance(images, dict):  # Firebase가 리스트를 dict로 돌려줄 때
            images = [images[key] for key in sorted(images, key=int)]
        return {
            "name": name,
            "seller": item.get("seller", ""),
            "price": format_price(item.get("price")),
            "category": item.get("category") or "작품",
            "image": images[0] if images else "",
        }