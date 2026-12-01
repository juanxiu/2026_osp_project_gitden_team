"""
리뷰 파트 Firebase 연결

팀 공통 database.py와 따로 둔 리뷰 전용 파일
- 리뷰 저장 위치:   review/<push로 자동 생성된 ID>
- 뽑기권 저장 위치: user/<아이디>/roulette_tickets   (룰렛 담당과 같이 쓰는 값)
- 상품 정보 위치:   item/<상품 ID>                   (상품 담당이 저장한 값을 읽기만 함)
"""
import os
import re

import firebase_admin
from firebase_admin import credentials, db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KEY_PATH = os.path.join(BASE_DIR, "authentication", "serviceAccountKey.json")
DB_URL = "https://opensw-f8acb-default-rtdb.firebaseio.com/"

TICKET_FIELD = "roulette_tickets"

# Firebase 키에 쓸 수 없는 글자: . $ # [ ] /
_SAFE_KEY = re.compile(r"^[^.$#\[\]/]+$")

# 상품 담당의 DB 연결 전까지 쓰는 예시 상품 (static/js/product-preview.js와 같은 값)
# item/<상품 ID>에 상품이 저장되면 그 값을 먼저 쓰고, 없을 때만 아래 값을 씀.
SAMPLE_PRODUCTS = {
    "flower-keyring": {"name": "뜨개 꽃 키링", "seller": "ewha_creator02", "price": "8,000원", "category": "키링", "image": "images/product_1.jpeg"},
    "linen": {"name": "린넨 스트링 파우치", "seller": "linen_sori", "price": "16,000원", "category": "파우치", "image": "images/product-list/linen.png"},
    "vase": {"name": "백유 미니 화병", "seller": "clay_onu", "price": "15,000원", "category": "도자기", "image": "images/product-list/vase.png"},
    "bookmark": {"name": "책장 그림 책갈피", "seller": "paper_momo", "price": "4,500원", "category": "문구", "image": "images/product-list/bookmark.png"},
    "postcard": {"name": "식물 드로잉 엽서", "seller": "slow_post", "price": "6,000원", "category": "문구", "image": "images/product-list/postcard.png"},
    "sunflower": {"name": "뜨개 해바라기 키링", "seller": "thread_sun", "price": "12,000원", "category": "키링", "image": "images/product-list/sunflower.png"},
    "beads": {"name": "청록 비즈 팔찌", "seller": "maker_bora", "price": "9,000원", "category": "액세서리", "image": "images/product-list/beads.png"},
}


def is_safe_key(value):
    """주소로 들어온 값을 Firebase 경로에 넣어도 되는지 확인"""
    return isinstance(value, str) and bool(_SAFE_KEY.match(value))


class ReviewDB:
    def __init__(self):
        # 다른 팀원 파일(database.py)이 먼저 연결했어도 오류가 나지 않게 한 번만 연결
        if not firebase_admin._apps:
            cred = credentials.Certificate(KEY_PATH)
            firebase_admin.initialize_app(cred, {"databaseURL": DB_URL})
        self.root = db.reference()

    # ---------- 리뷰 ----------
    def insert_review(self, data):
        """리뷰 하나를 저장하고 자동 생성된 리뷰 ID를 돌려줌"""
        return self.root.child("review").push(data).key

    def get_reviews(self, product_id=None):
        """[(리뷰 ID, 리뷰 정보), ...]를 최신순으로 돌려줌. product_id를 주면 그 작품 리뷰만."""
        reviews = self.root.child("review").get() or {}
        result = [
            (review_id, review)
            for review_id, review in reviews.items()
            if isinstance(review, dict) and (product_id is None or review.get("product_id") == product_id)
        ]
        result.sort(key=lambda item: item[1].get("created_at", ""), reverse=True)
        return result

    def get_review(self, review_id):
        """리뷰 하나를 돌려줌. 없거나 잘못된 ID면 None."""
        if not is_safe_key(review_id):
            return None
        review = self.root.child("review").child(review_id).get()
        return review if isinstance(review, dict) else None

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

    # ---------- 뽑기권 ----------
    def give_ticket(self, user_id, amount=1):
        """리뷰 미션 보상: 룰렛 뽑기권을 amount장 더함"""
        if not is_safe_key(user_id):
            return
        ref = self.root.child("user").child(user_id).child(TICKET_FIELD)
        ref.transaction(lambda current: (current or 0) + amount)

    # ---------- 상품 (읽기만) ----------
    def get_product(self, product_id):
        """리뷰 화면에 보여 줄 상품 정보. 없는 상품이면 None."""
        if not is_safe_key(product_id):
            return None
        item = self.root.child("item").child(product_id).get()
        if isinstance(item, dict):
            return {
                "name": item.get("name", product_id),
                "seller": item.get("seller", ""),
                "price": item.get("price", ""),
                "category": item.get("category", "작품"),
                "image": item.get("img_path") or item.get("image") or "",
            }
        return SAMPLE_PRODUCTS.get(product_id)
