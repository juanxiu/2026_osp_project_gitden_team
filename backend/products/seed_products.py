"""처음 화면에 보이던 예시 작품을 DB(item/<상품 이름>)에 넣는다.

    python backend/products/seed_products.py

이미 같은 이름의 상품이 있으면 건너뛴다.
(serviceAccountKey.json이 있으면 Firebase에, 없으면 로컬 JSON에 저장)
"""

SEED_PRODUCTS = {
    "flower-keyring": {
        "name": "뜨개 꽃 키링",
        "seller_id": "ewha_creator02",
        "price": 8000,
        "category": "키링",
        "status": "새 상품",
        "description": "코바늘로 정성껏 뜬 데이지 꽃 키링이에요. 크기는 약 6cm예요.",
        "commission": True,
        "address": "이화여자대학교 ECC",
        "address_detail": "B4층 입구 앞",
        "lat": 37.56225,
        "lng": 126.94685,
        "images": ["static/product/images/product_1.jpeg"],
        "review_count": 6,
    },
    "linen": {
        "name": "린넨 스트링 파우치",
        "seller_id": "linen_sori",
        "price": 16000,
        "category": "파우치",
        "status": "새 상품",
        "description": "열쇠와 이어폰처럼 작은 물건을 한곳에 모아 담는 린넨 파우치예요. 끈을 당겨 닫을 수 있어요.",
        "commission": True,
        "address": "이화여자대학교 정문",
        "images": ["static/product/images/product-list/linen.png"],
    },
    "vase": {
        "name": "백유 미니 화병",
        "seller_id": "clay_onu",
        "price": 15000,
        "category": "도자기",
        "status": "새 상품",
        "description": "책상이나 선반에 꽃 한 송이를 꽂아 두기 좋은 작은 화병이에요.",
        "commission": False,
        "address": "이화여자대학교 조형예술관",
        "images": ["static/product/images/product-list/vase.png"],
    },
    "bookmark": {
        "name": "책장 그림 책갈피",
        "seller_id": "paper_momo",
        "price": 4500,
        "category": "문구",
        "status": "새 상품",
        "description": "책장 그림을 담은 종이 책갈피예요. 읽던 페이지에 끼워 두세요.",
        "commission": False,
        "address": "이화여자대학교 중앙도서관",
        "images": ["static/product/images/product-list/bookmark.png"],
    },
    "postcard": {
        "name": "식물 드로잉 엽서",
        "seller_id": "slow_post",
        "price": 6000,
        "category": "문구",
        "status": "새 상품",
        "description": "잎맥과 줄기를 가는 선으로 그린 엽서예요. 뒷면에 짧은 안부를 적어 보세요.",
        "commission": True,
        "address": "이화여자대학교 학생문화관",
        "images": ["static/product/images/product-list/postcard.png"],
    },
    "sunflower": {
        "name": "뜨개 해바라기 키링",
        "seller_id": "thread_sun",
        "price": 12000,
        "category": "키링",
        "status": "새 상품",
        "description": "뜨개로 만든 해바라기 키링이에요. 가방이나 열쇠에 달아 사용할 수 있어요.",
        "commission": True,
        "address": "이화여자대학교 ECC",
        "images": ["static/product/images/product-list/sunflower.png"],
    },
    "beads": {
        "name": "청록 비즈 팔찌",
        "seller_id": "maker_bora",
        "price": 9000,
        "category": "액세서리",
        "status": "새 상품",
        "description": "청록색 비즈를 엮은 팔찌예요. 비즈마다 색과 무늬가 조금씩 달라요.",
        "commission": False,
        "address": "이화여자대학교 정문",
        "images": ["static/product/images/product-list/beads.png"],
    },
}

# 예전 목록 화면과 같은 순서로 보이도록 등록 시각을 조금씩 다르게 둔다.
SEED_CREATED_AT = 1794000000000


# 리뷰·커미션 화면(product-preview.js)이 쓰는 예전 영문 id → 상품 이름
LEGACY_IDS = {legacy_id: product["name"] for legacy_id, product in SEED_PRODUCTS.items()}


def seed(db):
    added = []
    for index, product in enumerate(SEED_PRODUCTS.values()):
        data = dict(product, created_at=SEED_CREATED_AT - index * 1000)
        if db.insert_item(product["name"], data):
            added.append(product["name"])
    return added


if __name__ == "__main__":
    import os
    import sys

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # backend/
    from app import create_app

    app = create_app()
    added = seed(app.config["DB"])
    print(f"[{app.config['DB'].backend}] 예시 상품 {len(added)}개를 넣었어요: {', '.join(added) or '없음'}")
