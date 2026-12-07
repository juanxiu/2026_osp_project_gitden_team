"""상품 파트 라우트 (상품 등록 · 등록 결과 · 상품 상세)

app.py에서 등록한다.
    from routes.products import products_bp
    app.register_blueprint(products_bp)

주소
    GET  /products/new                상품 등록 화면 (로그인 필요)
    POST /products                    상품 저장 -> 등록 결과로 이동
    GET  /item/<상품 이름>/result      등록 결과
    GET  /item/<상품 이름>             상품 상세
    GET  /api/products                상품 목록 JSON (목록 화면 연동용)
    GET  /api/products/<상품 이름>     상품 하나 JSON
    GET  /static/item-images/<사진 ID>.jpg   Firebase에 저장한 상품 사진

사진은 Firebase item_images/<사진 ID>에 줄여서 저장하므로, 어느 팀원 컴퓨터에서 켜도 같은 사진이 보인다.

주소를 세 가지로 나눠서 서로 겹치지 않게 한다.
    - 등록 화면: /products/new          (고정 주소)
    - 저장된 상품: /item/<상품 이름>    (상품 이름이 "new"여도 등록 화면과 겹치지 않음)
    - 예시 상품 별칭: linen, vase ...   (routes/product_seed.py의 LEGACY_IDS, 상품 이름으로는 등록 불가)

저장 위치: item/<상품 이름> (database.py의 DBhandler)
상품 목록(/)은 목록 담당 파트라 여기서 다루지 않는다.
"""

import os

import base64
import binascii
import re

from flask import Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request, session, url_for
from werkzeug.routing import BuildError

from database import DBhandler, is_valid_key
from routes.product_form import (
    MAX_IMAGES,
    STATUSES,
    shrink_pictures,
    to_item,
    to_product,
    validate_product,
)
from routes.product_seed import LEGACY_IDS

DB = DBhandler()

products_bp = Blueprint("products", __name__)

SESSION_USER_KEY = "id"  # 로그인 담당이 session에 아이디를 넣는 이름

# 상품 등록 화면에 들어 있던 카카오맵 JavaScript 키 (카카오 콘솔의 도메인 제한으로 보호된다)
DEFAULT_KAKAO_JS_KEY = "30d79ba72d8ca7ec127139ddf55b5b2d"

DUPLICATE_NAME = "이미 등록된 상품명이에요. 다른 제목을 입력해 주세요."
RESELECT_PICTURE = "사진을 다시 선택해 주세요."


# ---------- 템플릿에서 쓰는 값 ----------

@products_bp.app_template_filter("won")
def won(value):
    try:
        return f"{int(value):,}원"
    except (TypeError, ValueError):
        return ""


@products_bp.app_template_filter("image_url")
def image_url(path):
    """img_path("static/uploads/a.jpg")를 브라우저 주소로 바꾼다."""
    if not path:
        return url_for("static", filename="images/product-register/add-photo.svg")
    if path.startswith(("http://", "https://", "/")):
        return path
    return url_for("static", filename=path.removeprefix("static/"))


@products_bp.context_processor
def page_values():
    return {
        "kakao_key": os.environ.get("KAKAO_JS_KEY", DEFAULT_KAKAO_JS_KEY),
        "login_url": _url_or("/login", "auth.login"),
        "login_user": session.get(SESSION_USER_KEY),
    }


# ---------- 상품 등록 ----------

@products_bp.get("/products/new")
def register():
    return _form_page()


@products_bp.post("/products")
def create():
    seller_id = session.get(SESSION_USER_KEY)
    if not seller_id:
        return _form_page(status=401)

    product, pictures, errors = validate_product(request.form, request.files, seller_id)
    values = dict(product, product_name=product["name"], price=request.form.get("price", ""))
    if not errors and not DB.item_duplicate_check(product["name"]):
        errors = {"product_name": DUPLICATE_NAME}
    if errors:
        # 보안상 브라우저가 고른 사진을 다시 채울 수 없으므로, 사진 칸에도 안내를 띄운다.
        errors.setdefault("picture", RESELECT_PICTURE)
        return _form_page(values, errors, 409 if errors.get("product_name") == DUPLICATE_NAME else 400)

    try:
        images, product["images"] = shrink_pictures(pictures)
    except ValueError as error:
        return _form_page(values, {"picture": str(error)}, 400)

    # 사진을 먼저 저장해서, 저장된 상품이 없는 사진을 가리키는 일이 없게 한다.
    try:
        DB.insert_item_images(images)
        inserted = DB.insert_item(product["name"], to_item(product))
    except Exception:
        _forget_images(images)
        current_app.logger.exception("Firebase 상품 저장 실패")
        return _form_page(values, {"form": "상품을 저장하지 못했어요. 잠시 뒤 다시 시도해 주세요."}, 500)
    if not inserted:
        # 위의 확인과 저장 사이에 같은 이름이 먼저 저장됨: 먼저 저장된 상품을 그대로 두고 거절한다.
        _forget_images(images)
        return _form_page(values, {"product_name": DUPLICATE_NAME, "picture": RESELECT_PICTURE}, 409)

    # 새로고침해도 다시 등록되지 않도록 결과 화면으로 보낸다. (Post/Redirect/Get)
    return redirect(url_for("products.result", product_id=product["name"]), 303)


IMAGE_ID = re.compile(r"[0-9a-f]{32}")


@products_bp.get("/static/item-images/<image_id>.jpg")
def item_image(image_id):
    """Firebase에 저장한 상품 사진을 보여 준다. 사진 ID는 바뀌지 않으므로 브라우저가 오래 저장해 두어도 된다."""
    if not IMAGE_ID.fullmatch(image_id):
        abort(404)
    encoded = DB.get_item_image(image_id)
    if not isinstance(encoded, str):
        abort(404)
    try:
        data = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        abort(404)
    response = Response(data, mimetype="image/jpeg")
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


@products_bp.errorhandler(413)
def too_large(_error):
    # 너무 큰 요청은 본문을 읽을 수 없으므로 빈 폼으로 다시 보여 준다. (상품 화면에서 난 413만 처리)
    errors = {"form": "사진 용량이 너무 커요. 한 장에 5MB 이하, 최대 5장까지 다시 골라 주세요."}
    return _form_page(None, errors, 413)


# ---------- 등록 결과 · 상품 상세 ----------

@products_bp.get("/item/<product_id>/result")
def result(product_id):
    product = _load(product_id)
    return render_template("product/product_result.html", product=product) if product else _not_found()


@products_bp.get("/item/<product_id>")
def detail(product_id):
    product = _load(product_id)
    if not product:
        return _not_found()
    others = [p for p in _all_products() if p["id"] != product_id]
    others.sort(key=lambda p: p.get("category") != product.get("category"))  # 같은 카테고리 먼저
    user_id = session.get(SESSION_USER_KEY)
    return render_template(
        "product/product_detail.html",
        product=product,
        related=others[:4],
        links=_product_links(product_id),
        liked=set(DB.get_likes(user_id)) if user_id else set(),
    )


@products_bp.post("/item/<product_id>/like")
def like(product_id):
    """관심 담기/빼기. 로그인한 사람만, 결과는 {"liked": true/false}."""
    user_id = session.get(SESSION_USER_KEY)
    if not user_id:
        return jsonify({"error": "login_required"}), 401
    if not _load(product_id):
        return jsonify({"error": "not_found"}), 404
    data = request.get_json(silent=True) or {}
    liked = data.get("liked")
    if not isinstance(liked, bool):
        liked = product_id not in DB.get_likes(user_id)
    if not DB.set_like(user_id, product_id, liked):
        return jsonify({"error": "bad_name"}), 400
    return jsonify({"liked": liked})


@products_bp.get("/api/products")
def api_list():
    return jsonify([_api_view(product) for product in _all_products()])


@products_bp.get("/api/products/<product_id>")
def api_detail(product_id):
    product = _load(product_id)
    if not product:
        return jsonify({"error": "not_found"}), 404
    return jsonify(_api_view(product))


# ---------- 예전 정적 주소 호환 ----------
# 리뷰 화면은 /templates/product_detail.html?product=<상품 ID>로 상세를 연다.
# 상품 ID가 저장된 상품 이름이면 그 상품을, 아니면 예시 상품 별칭(linen 등)으로 본다.

@products_bp.get("/templates/product_detail.html")
def legacy_detail():
    product = request.args.get("product") or "flower-keyring"
    name = product if _load(product) else LEGACY_IDS.get(product, product)
    return redirect(url_for("products.detail", product_id=name))


@products_bp.get("/templates/product_register.html")
def legacy_register():
    return redirect(url_for("products.register"))


@products_bp.get("/templates/product_not_found.html")
def legacy_not_found():
    return _not_found()


# ---------- 도움 함수 ----------

def _forget_images(images):
    try:
        DB.delete_item_images(list(images))
    except Exception:
        current_app.logger.exception("저장하지 못한 상품의 사진을 지우지 못함")


def _load(name):
    item = DB.get_item_byname(name) if is_valid_key(name) else None
    return to_product(name, item) if isinstance(item, dict) else None


def _all_products():
    """최근에 등록한 상품이 먼저 오도록 정렬한다. (등록 시각이 없는 예전 상품은 뒤로)"""
    products = [to_product(name, item) for name, item in DB.get_items().items() if isinstance(item, dict)]
    products.sort(key=lambda product: product.get("created_at") or 0, reverse=True)
    return products


# ---------- 상품 목록(/) 묶음 ----------
# 두 묶음 모두 등록된 상품 전체를 보여 주고, 순서만 다르다. 묶음마다 페이지를 따로 넘긴다.

CATALOG_PAGE_SIZE = 6
CATALOG_SECTIONS = [
    {
        "key": "desk",
        "title": "책상 위 작은 물건",
        "lead": "책을 펼치고, 엽서를 쓰고, 꽃 한 송이를 꽂는 자리.",
        "order": "최신순",
    },
    {
        "key": "bag",
        "title": "가방에 넣고 다니는 것들",
        "lead": "매일 챙기는 물건에 손으로 만든 디테일을 더해요.",
        "order": "낮은 가격순",
    },
]


def catalog_sections(args, liked=frozenset()):
    """상품 목록 화면의 묶음들. args의 desk=2, bag=3처럼 묶음마다 페이지 번호를 받는다."""
    try:
        newest = _all_products()
    except Exception:
        current_app.logger.exception("상품 목록을 불러오지 못했어요.")
        newest = []
    orders = {
        "desk": newest,
        "bag": sorted(newest, key=lambda product: (product.get("price") or 0, product["name"])),
    }
    pages = {section["key"]: _page_number(args.get(section["key"])) for section in CATALOG_SECTIONS}

    sections = []
    for section in CATALOG_SECTIONS:
        key = section["key"]
        products = orders[key]
        page_count = max(1, -(-len(products) // CATALOG_PAGE_SIZE))
        page = min(pages[key], page_count)
        start = (page - 1) * CATALOG_PAGE_SIZE

        def page_url(number, key=key):
            # 다른 묶음의 페이지는 그대로 두고 이 묶음만 넘긴다.
            values = {other: pages[other] for other in pages if other != key and pages[other] > 1}
            if number > 1:
                values[key] = number
            return url_for("index", **values) + "#" + key

        sections.append(dict(
            section,
            products=[_catalog_card(product, liked) for product in products[start:start + CATALOG_PAGE_SIZE]],
            page=page,
            pages=[{"number": n, "url": page_url(n)} for n in range(1, page_count + 1)],
            next_url=page_url(page + 1) if page < page_count else None,
        ))
    return sections


def _page_number(value):
    try:
        return max(1, int(value))
    except (TypeError, ValueError):
        return 1


def liked_ids():
    user_id = session.get(SESSION_USER_KEY)
    if not user_id:
        return set()
    try:
        return set(DB.get_likes(user_id))
    except Exception:
        current_app.logger.exception("찜 목록을 불러오지 못했어요.")
        return set()


def _catalog_card(product, liked=frozenset()):
    return {
        "name": product["name"],
        "seller": product["seller_id"],
        "price": product.get("price"),
        "image": product["images"][0] if product["images"] else "",
        "url": url_for("products.detail", product_id=product["id"]),
        "liked": product["id"] in liked,
    }


def _api_view(product):
    return {
        "id": product["id"],
        "name": product["name"],
        "seller": product["seller_id"],
        "price": won(product.get("price") or 0),
        "image": image_url(product["images"][0]) if product["images"] else "",
        "commission": product["commission"],
        "url": url_for("products.detail", product_id=product["id"]),
    }


def _product_links(product_id):
    """상세 화면에서 다른 팀원 화면으로 가는 주소. 저장된 상품 이름을 그대로 넘긴다."""
    return {
        "reviews": _url_or(f"/reviews?product={product_id}", "reviews.reviews", product=product_id),
        "write_review": _url_or(f"/reg_review?product={product_id}", "reviews.reg_review", product=product_id),
        "commission": _url_or(f"/commission/{product_id}", "commission.form", name=product_id),
    }


def _url_or(fallback, endpoint, **values):
    try:
        return url_for(endpoint, **values)
    except BuildError:
        return fallback


def _form_page(values=None, errors=None, status=200):
    user_id = session.get(SESSION_USER_KEY)
    values = values or {"status": STATUSES[0]}
    values["seller_id"] = user_id or ""
    return render_template(
        "product/product_register.html",
        values=values,
        errors=errors or {},
        statuses=STATUSES,
        max_images=MAX_IMAGES,
        need_login=not user_id,
    ), status


def _not_found():
    return render_template("product/product_not_found.html"), 404
