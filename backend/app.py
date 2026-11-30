"""깃든마켓 Flask 서버.

    pip install -r requirements.txt
    python backend/app.py      # 저장소 맨 위 폴더에서 실행, http://localhost:5000

backend/authentication/firebase_auth.json이 있으면 Firebase Realtime Database를,
없으면 backend/data/local_db.json을 저장소로 쓴다.
화면(templates/)과 정적 파일(static/)은 팀원들과 같이 쓰므로 저장소 맨 위에 그대로 둔다.
"""

import math
import os

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from database import DBhandler
from product_form import (
    CATEGORIES,
    MAX_IMAGES,
    STATUSES,
    remove_pictures,
    save_pictures,
    validate_product,
)

BACKEND = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BACKEND)  # 저장소 맨 위 폴더 (templates/, static/, 팀원들의 html)
PER_PAGE = 6

# 목록 화면의 주제별 모음. 상품 id 순서대로 보여 준다.
COLLECTIONS = [
    {
        "id": "desk",
        "title": "책상 위 작은 물건",
        "text": "책을 펼치고, 엽서를 쓰고, 꽃 한 송이를 꽂는 자리.",
        "products": ["vase", "bookmark", "postcard"],
    },
    {
        "id": "bag",
        "title": "가방에 넣고 다니는 것들",
        "text": "매일 챙기는 물건에 손으로 만든 디테일을 더해요.",
        "products": ["linen", "sunflower", "beads"],
    },
]

# 팀원들이 만든 정적 화면(리뷰, 회원가입, 커미션 등)을 Flask에서도 그대로 열기 위한 목록
LEGACY_ROOT_DIRS = {"assets", "images", "css"}
LEGACY_EXTENSIONS = {".html", ".css", ".js", ".svg", ".png", ".jpg", ".jpeg", ".webp"}
PRODUCT_TEMPLATES = {"product_list.html", "product_detail.html", "product_register.html",
                     "product_result.html", "product_not_found.html"}


def create_app(test_config=None):
    app = Flask(
        __name__,
        template_folder=os.path.join(ROOT, "templates"),
        static_folder=os.path.join(ROOT, "static"),
    )
    app.config.update(
        MAX_CONTENT_LENGTH=(MAX_IMAGES * 5 + 2) * 1024 * 1024,
        FIREBASE_CONFIG=os.path.join(BACKEND, "authentication", "firebase_auth.json"),
        LOCAL_DB=os.path.join(BACKEND, "data", "local_db.json"),
        SEED_LOCAL_DB=True,
    )
    if test_config:
        app.config.update(test_config)

    db = app.config.get("DB") or DBhandler.from_config(app.config["FIREBASE_CONFIG"], app.config["LOCAL_DB"])
    app.config["DB"] = db
    if db.backend == "local" and app.config["SEED_LOCAL_DB"] and db.count_products() == 0:
        from seed_products import seed

        seed(db)

    register_filters(app)
    register_routes(app, db)
    return app


def register_filters(app):
    @app.context_processor
    def kakao_key():
        return {"kakao_key": os.environ.get("KAKAO_JS_KEY", DEFAULT_KAKAO_JS_KEY)}

    @app.template_filter("won")
    def won(value):
        try:
            return f"{int(value):,}원"
        except (TypeError, ValueError):
            return ""

    @app.template_filter("image_url")
    def image_url(path):
        return url_for("static", filename=path) if path else url_for(
            "static", filename="images/product-register/add-photo.svg")


def register_routes(app, db):
    def not_found():
        return render_template("product_not_found.html"), 404

    def form_page(values=None, errors=None, status=200):
        return render_template(
            "product_register.html",
            values=values or {"seller_id": "ewha_creator02", "status": STATUSES[0]},
            errors=errors or {},
            categories=CATEGORIES,
            statuses=STATUSES,
            max_images=MAX_IMAGES,
        ), status

    # ---------- 상품 목록 ----------

    @app.get("/")
    def product_list():
        products = db.get_products()
        query = request.args.get("q", "").strip()
        page = request.args.get("page", 1, type=int)

        if query:
            words = query.lower().split()
            products = [p for p in products if all(word in _search_text(p) for word in words)]

        pages = max(1, math.ceil(len(products) / PER_PAGE))
        page = min(max(page, 1), pages)
        by_id = {product["id"]: product for product in db.get_products()}

        return render_template(
            "product_list.html",
            query=query,
            featured=db.get_products()[:2],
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

    @app.get("/products/new")
    def product_register():
        return form_page()

    @app.post("/products")
    def create_product():
        product, pictures, errors = validate_product(request.form, request.files)
        if errors:
            values = dict(product, product_name=product["name"], price=request.form.get("price", ""))
            return form_page(values, errors, 400)

        images = save_pictures(pictures, app.static_folder)
        product["images"] = images
        try:
            product_id = db.insert_product(product)
        except Exception:
            remove_pictures(images, app.static_folder)
            app.logger.exception("상품 저장 실패")
            errors = {"form": "상품을 저장하지 못했어요. 잠시 뒤 다시 시도해 주세요."}
            return form_page(dict(product, product_name=product["name"]), errors, 500)

        # 새로고침해도 다시 등록되지 않도록 결과 화면으로 보낸다. (Post/Redirect/Get)
        return redirect(url_for("product_result", product_id=product_id), 303)

    @app.errorhandler(413)
    def too_large(_error):
        # 너무 큰 요청은 본문을 읽을 수 없으므로 빈 폼으로 다시 보여 준다.
        errors = {"form": "사진 용량이 너무 커요. 한 장에 5MB 이하, 최대 5장까지 다시 골라 주세요."}
        return form_page(None, errors, 413)

    # ---------- 등록 결과 · 상품 상세 ----------

    @app.get("/products/<product_id>/result")
    def product_result(product_id):
        product = db.get_product(product_id)
        return render_template("product_result.html", product=product) if product else not_found()

    @app.get("/products/<product_id>")
    def product_detail(product_id):
        product = db.get_product(product_id)
        if not product:
            return not_found()
        others = [p for p in db.get_products() if p["id"] != product_id]
        others.sort(key=lambda p: p.get("category") != product.get("category"))  # 같은 카테고리 먼저
        return render_template(
            "product_detail.html",
            product=product,
            related=others[:4],
        )

    @app.get("/api/products/<product_id>")
    def product_api(product_id):
        product = db.get_product(product_id)
        if not product:
            return jsonify({"error": "not_found"}), 404
        image = product["images"][0] if product["images"] else ""
        return jsonify({
            "id": product["id"],
            "name": product.get("name", ""),
            "seller": product.get("seller_id", ""),
            "price": f"{int(product.get('price') or 0):,}원",
            "category": product.get("category", ""),
            "image": url_for("static", filename=image) if image else "",
            "description": product.get("description", ""),
            "commission": product["commission"],
            "reviewCount": int(product.get("review_count") or 0),
        })

    # ---------- 예전 정적 주소 호환 ----------
    # 리뷰·커미션 화면은 아직 templates/product_detail.html?product=... 같은 주소로 연결된다.

    @app.get("/product_list.html")
    def legacy_list():
        return redirect(url_for("product_list"))

    @app.get("/templates/<path:filename>")
    def legacy_template(filename):
        product_id = request.args.get("product")
        if filename == "product_detail.html":
            return redirect(url_for("product_detail", product_id=product_id or "flower-keyring"))
        if filename == "product_register.html":
            return redirect(url_for("product_register"))
        if filename in ("product_result.html", "product_not_found.html"):
            return not_found() if filename == "product_not_found.html" else redirect(url_for("product_list"))
        if filename.endswith(".html") and "/" not in filename and filename not in PRODUCT_TEMPLATES:
            return send_from_directory(os.path.join(ROOT, "templates"), filename)
        abort(404)

    @app.get("/<path:filename>")
    def legacy_file(filename):
        top = filename.split("/", 1)[0]
        extension = os.path.splitext(filename)[1].lower()
        allowed_place = ("/" not in filename) or top in LEGACY_ROOT_DIRS
        if allowed_place and extension in LEGACY_EXTENSIONS:
            return send_from_directory(ROOT, filename)
        abort(404)


# templates/product_register.html에 이미 들어 있는 카카오맵 JavaScript 키 (도메인 제한으로 보호된다)
DEFAULT_KAKAO_JS_KEY = "30d79ba72d8ca7ec127139ddf55b5b2d"


def _search_text(product):
    return " ".join(
        str(product.get(key, "")) for key in ("name", "seller_id", "category", "description")
    ).lower()


if __name__ == "__main__":
    application = create_app()
    print(f" * 저장소: {application.config['DB'].backend}")
    application.run(debug=True, port=5000)
