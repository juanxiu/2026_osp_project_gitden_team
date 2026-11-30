"""상품 파트의 주소(라우트).

| 주소                         | 함수        | 화면                          |
| ---------------------------- | ----------- | ----------------------------- |
| GET  /                       | index       | templates/product/product_list.html     |
| GET  /products/new           | register    | templates/product/product_register.html |
| POST /products               | create      | (저장 후 등록 결과로 이동)    |
| GET  /products/<id>/result   | result      | templates/product/product_result.html   |
| GET  /products/<id>          | detail      | templates/product/product_detail.html   |
| GET  /api/products/<id>      | api_detail  | 리뷰·커미션 화면용 JSON        |
"""

import math
import os

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, url_for

from .seed_products import LEGACY_IDS
from .product_form import MAX_IMAGES, STATUSES, remove_pictures, save_pictures, validate_product

bp = Blueprint("products", __name__)

PER_PAGE = 6

# 상품 등록 화면에 들어 있던 카카오맵 JavaScript 키 (카카오 콘솔의 도메인 제한으로 보호된다)
DEFAULT_KAKAO_JS_KEY = "30d79ba72d8ca7ec127139ddf55b5b2d"

# 목록 화면의 주제별 모음. 상품 이름 순서대로 보여 준다.
COLLECTIONS = [
    {
        "id": "desk",
        "title": "책상 위 작은 물건",
        "text": "책을 펼치고, 엽서를 쓰고, 꽃 한 송이를 꽂는 자리.",
        "products": ["백유 미니 화병", "책장 그림 책갈피", "식물 드로잉 엽서"],
    },
    {
        "id": "bag",
        "title": "가방에 넣고 다니는 것들",
        "text": "매일 챙기는 물건에 손으로 만든 디테일을 더해요.",
        "products": ["린넨 스트링 파우치", "뜨개 해바라기 키링", "청록 비즈 팔찌"],
    },
]


def db():
    return current_app.config["DB"]


# ---------- 템플릿에서 쓰는 필터 ----------

@bp.app_template_filter("won")
def won(value):
    try:
        return f"{int(value):,}원"
    except (TypeError, ValueError):
        return ""


@bp.app_template_filter("image_url")
def image_url(path):
    """img_path("static/uploads/a.jpg")를 브라우저 주소로 바꾼다."""
    if not path:
        return url_for("static", filename="product/images/product-register/add-photo.svg")
    if path.startswith(("http://", "https://", "/")):
        return path
    return url_for("static", filename=path.removeprefix("static/"))


@bp.app_context_processor
def kakao_key():
    return {"kakao_key": os.environ.get("KAKAO_JS_KEY", DEFAULT_KAKAO_JS_KEY)}


# ---------- 상품 목록 ----------

@bp.get("/")
def index():
    all_products = db().get_products()
    query = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)

    products = all_products
    if query:
        words = query.lower().split()
        products = [p for p in products if all(word in _search_text(p) for word in words)]

    pages = max(1, math.ceil(len(products) / PER_PAGE))
    page = min(max(page, 1), pages)
    by_id = {product["id"]: product for product in all_products}

    return render_template(
        "product/product_list.html",
        query=query,
        featured=all_products[:2],
        collections=[
            dict(collection, items=[by_id[pid] for pid in collection["products"] if pid in by_id])
            for collection in COLLECTIONS
        ],
        products=products[(page - 1) * PER_PAGE: page * PER_PAGE],
        total=len(products),
        page=page,
        pages=pages,
    )


# ---------- 상품 등록 ----------

@bp.get("/products/new")
def register():
    return _form_page()


@bp.post("/products")
def create():
    product, pictures, errors = validate_product(request.form, request.files)
    if errors:
        # 보안상 브라우저가 고른 사진을 다시 채울 수 없으므로, 사진 칸에도 안내를 띄운다.
        errors.setdefault("picture", "사진을 다시 선택해 주세요.")
        values = dict(product, product_name=product["name"], price=request.form.get("price", ""))
        return _form_page(values, errors, 400)

    name = product["name"]
    values = dict(product, product_name=name, price=request.form.get("price", ""))
    if not db().item_duplicate_check(name):
        errors = {"product_name": "이미 등록된 상품명이에요. 다른 제목을 입력해 주세요.",
                  "picture": "사진을 다시 선택해 주세요."}
        return _form_page(values, errors, 409)

    static_folder = current_app.static_folder
    images = save_pictures(pictures, static_folder)
    product["images"] = images
    try:
        inserted = db().insert_item(name, product)
    except Exception:
        remove_pictures(images, static_folder)
        current_app.logger.exception("Firebase 상품 저장 실패")
        errors = {"form": "상품을 저장하지 못했어요. 잠시 뒤 다시 시도해 주세요."}
        return _form_page(values, errors, 500)
    if not inserted:  # 검사와 저장 사이에 같은 이름이 먼저 등록된 경우
        remove_pictures(images, static_folder)
        errors = {"product_name": "이미 등록된 상품명이에요. 다른 제목을 입력해 주세요.",
                  "picture": "사진을 다시 선택해 주세요."}
        return _form_page(values, errors, 409)

    # 새로고침해도 다시 등록되지 않도록 결과 화면으로 보낸다. (Post/Redirect/Get)
    return redirect(url_for("products.result", product_id=name), 303)


@bp.app_errorhandler(413)
def too_large(_error):
    # 너무 큰 요청은 본문을 읽을 수 없으므로 빈 폼으로 다시 보여 준다.
    errors = {"form": "사진 용량이 너무 커요. 한 장에 5MB 이하, 최대 5장까지 다시 골라 주세요."}
    return _form_page(None, errors, 413)


# ---------- 등록 결과 · 상품 상세 ----------

@bp.get("/products/<product_id>/result")
def result(product_id):
    product = db().get_product(product_id)
    return render_template("product/product_result.html", product=product) if product else _not_found()


@bp.get("/products/<product_id>")
def detail(product_id):
    product = db().get_product(product_id)
    if not product:
        return _not_found()
    others = [p for p in db().get_products() if p["id"] != product_id]
    others.sort(key=lambda p: p.get("category") != product.get("category"))  # 같은 카테고리 먼저
    return render_template("product/product_detail.html", product=product, related=others[:4])


@bp.get("/api/products/<product_id>")
def api_detail(product_id):
    product = db().get_product(product_id)
    if not product:
        return jsonify({"error": "not_found"}), 404
    image = image_url(product["images"][0]) if product["images"] else ""
    return jsonify({
        "id": product["id"],
        "name": product.get("name", ""),
        "seller": product.get("seller_id", ""),
        "price": won(product.get("price") or 0),
        "category": product.get("category", ""),
        "image": image,
        "description": product.get("description", ""),
        "commission": product["commission"],
        "reviewCount": int(product.get("review_count") or 0),
    })


# ---------- 예전 정적 주소 호환 ----------
# 리뷰·커미션 화면은 아직 templates/product_detail.html?product=... 같은 주소로 연결된다.

@bp.get("/product_list.html")
def legacy_list():
    return redirect(url_for("products.index"))


@bp.get("/templates/product_detail.html")
def legacy_detail():
    # 리뷰 화면은 예전 영문 id(linen 등)로 연결되므로 상품 이름으로 바꿔 준다.
    product = request.args.get("product") or "flower-keyring"
    return redirect(url_for("products.detail", product_id=LEGACY_IDS.get(product, product)))


@bp.get("/templates/product_register.html")
def legacy_register():
    return redirect(url_for("products.register"))


@bp.get("/templates/product_result.html")
def legacy_result():
    return redirect(url_for("products.index"))


@bp.get("/templates/product_not_found.html")
def legacy_not_found():
    return _not_found()


# ---------- 도움 함수 ----------

def _form_page(values=None, errors=None, status=200):
    return render_template(
        "product/product_register.html",
        values=values or {"seller_id": "ewha_creator02", "status": STATUSES[0]},
        errors=errors or {},
        statuses=STATUSES,
        max_images=MAX_IMAGES,
    ), status


def _not_found():
    return render_template("product/product_not_found.html"), 404


def _search_text(product):
    return " ".join(
        str(product.get(key, "")) for key in ("name", "seller_id", "category", "description")
    ).lower()
