"""
리뷰 파트 라우트

app.py에 아래 두 줄을 넣으면 연결됨.
    from routes.reviews import reviews_bp
    app.register_blueprint(reviews_bp)

주소
    GET  /reviews?product=<상품ID>&filter=&sort=&page=   리뷰 목록
    GET  /reg_review?product=<상품ID>                     리뷰 작성 화면 (로그인 필요)
    POST /submit_review                                   리뷰 저장
    GET  /view_review_detail/<리뷰ID>?photo=<번호>        리뷰 상세
    POST /reviews/<리뷰ID>/helpful                        도움돼요 누르기 / 취소

사진은 상품 사진과 같은 방식으로 줄여서 Firebase item_images/<사진 ID>에 저장하고,
리뷰에는 static/item-images/<사진 ID>.jpg 주소를 적는다. (사진은 routes/products.py가 보여 줌)
그래서 어느 팀원 컴퓨터에서 켜도 같은 사진이 보인다.
"""
import os
from collections import Counter
from datetime import datetime
from math import ceil
from urllib.parse import quote

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for

from review_db import ReviewDB, legacy_id, product_key
from routes.product_form import shrink_pictures  # 상품 사진과 같은 방법으로 줄여서 저장 (item_images)

reviews_bp = Blueprint("reviews", __name__)
DB = ReviewDB()

# ---------- 다른 팀원 페이지 주소 ----------
# 팀원 라우트 이름이 정해지면 여기만 바꾸기. 리뷰 화면 3개의 링크 모두 바뀜.
LINKS = {
    "product_list": "/",
    # 상품 파트(products Blueprint)가 등록돼 있으면 그쪽 주소(/products/<상품 이름>)를 쓰고,
    # 아직 없으면 아래 정적 화면 주소를 씀. (product_detail_url, review_template_values 참고)
    "product_detail": "/templates/product_detail.html",  # ?product=<영문 ID>가 뒤에 붙음
    "login": "/login",
    "logout": "/logout",
    "roulette": "/roulette",
    "room": "/room",
    "product_register": "/templates/product_register.html",
}
SESSION_USER_KEY = "id"  # 로그인 담당이 session에 아이디를 넣는 이름

# ---------- 리뷰 작성 항목 ----------
DETAIL_OPTIONS = [
    ("color", "색감", ["사진과 같아요", "조금 달라요", "많이 달라요"]),
    ("size", "크기", ["생각보다 커요", "사진과 같아요", "생각보다 작아요"]),
    ("finish", "마감", ["꼼꼼해요", "보통이에요", "아쉬워요"]),
]
KEYWORDS = [
    "사진과 색감이 같아요", "마감이 꼼꼼해요", "선물용으로 좋아요", "포장이 예뻐요",
    "크기가 딱 좋아요", "약속을 잘 지켜요", "재구매하고 싶어요", "작가님이 친절해요",
]
MAX_KEYWORDS = 3
TITLE_MAX = 100
CONTENT_MIN, CONTENT_MAX = 20, 2000
MAX_PHOTOS = 5
MAX_PHOTO_BYTES = 5 * 1024 * 1024
PHOTO_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

PER_PAGE = 4
FILTERS = {"all", "photo", "5", "4", "low"}
SORTS = {"recommend", "latest", "high", "low"}
RATING_WORDS = {5: "최고예요", 4: "좋아요", 3: "보통이에요", 2: "아쉬워요", 1: "별로예요"}
AVATAR_COLORS = ["#f2e6c9", "#dfe9f5", "#e8f0dc", "#f4dfe4", "#e9e1f3", "#f6e3d3"]


# ---------- 공통 도우미 ----------
def current_user():
    return session.get(SESSION_USER_KEY)


def static_url(path):
    """DB에 저장된 사진 경로를 화면에서 쓸 주소로 바꿈"""
    if not path:
        return ""
    if path.startswith(("http://", "https://")):
        return path
    path = path.lstrip("/")
    if path.startswith("static/"):
        path = path[len("static/"):]
    return url_for("static", filename=path)


def has_route(endpoint):
    """다른 팀원의 Blueprint가 app.py에 등록돼 있는지 확인"""
    return endpoint in current_app.view_functions


def product_detail_url(name):
    """상품 상세 주소: 상품 파트가 연결돼 있으면 /products/<상품 이름>, 아니면 예전 정적 화면"""
    if has_route("products.detail"):
        return url_for("products.detail", product_id=name)
    return f"{LINKS['product_detail']}?product={quote(legacy_id(name))}"


def product_view(product_id, product):
    return {
        "id": product_id,
        "name": product["name"],
        "seller": product.get("seller", ""),
        "price": product.get("price", ""),
        "category": product.get("category", "작품"),
        "image": static_url(product.get("image", "")),
        "detail_url": product_detail_url(product_id),
    }


def review_view(review_id, review):
    """DB에서 꺼낸 리뷰를 템플릿에서 쓰기 좋은 모양으로 정리"""
    user = review.get("user_id", "")
    helpful_users = review.get("helpful_users") or {}
    created = review.get("created_at", "")
    return {
        "id": review_id,
        "user": user,
        "avatar": AVATAR_COLORS[sum(map(ord, user)) % len(AVATAR_COLORS)] if user else AVATAR_COLORS[0],
        "date": created[:10].replace("-", "."),
        "rating": int(review.get("rating", 0)),
        "title": review.get("title", ""),
        "content": review.get("content", ""),
        "keywords": review.get("keywords") or [],
        "detail": review.get("detail") or {},
        "photos": [static_url(p) for p in (review.get("img_paths") or [])],
        "helpful": len(helpful_users),
        "helpful_active": current_user() in helpful_users,
        "url": url_for("reviews.review_detail", review_id=review_id),
    }


def summarize(reviews):
    """평균 별점, 별점 분포, 많이 고른 키워드 계산"""
    total = len(reviews)
    ratings = [int(r.get("rating", 0)) for _, r in reviews]
    counts = Counter(ratings)
    keyword_counts = Counter(k for _, r in reviews for k in (r.get("keywords") or []))
    percent = (lambda n: round(n / total * 100)) if total else (lambda n: 0)
    return {
        "total": total,
        "average": round(sum(ratings) / total, 1) if total else 0,
        "distribution": [(score, percent(counts[score])) for score in (5, 4, 3, 2, 1)],
        "keywords": [(k, percent(n)) for k, n in keyword_counts.most_common(3)],
        "photo_count": sum(1 for _, r in reviews if r.get("img_paths")),
        "count_5": counts[5],
        "count_4": counts[4],
        "count_low": sum(counts[s] for s in (1, 2, 3)),
    }


def apply_filter_and_sort(reviews, filter_by, sort_by):
    if filter_by == "photo":
        reviews = [x for x in reviews if x[1].get("img_paths")]
    elif filter_by in ("5", "4"):
        reviews = [x for x in reviews if int(x[1].get("rating", 0)) == int(filter_by)]
    elif filter_by == "low":
        reviews = [x for x in reviews if int(x[1].get("rating", 0)) <= 3]

    # reviews는 이미 최신순이라, sorted가 같은 값끼리는 최신순을 유지
    if sort_by == "recommend":
        reviews = sorted(reviews, key=lambda x: len(x[1].get("helpful_users") or {}), reverse=True)
    elif sort_by == "high":
        reviews = sorted(reviews, key=lambda x: int(x[1].get("rating", 0)), reverse=True)
    elif sort_by == "low":
        reviews = sorted(reviews, key=lambda x: int(x[1].get("rating", 0)))
    return reviews


def load_product(product_id):
    """상품 정보를 화면용으로 돌려줌. 없는 상품이면 None."""
    product = DB.get_product(product_id) if product_id else None
    return product_view(product_id, product) if product else None


def not_found_page():
    """없는 리뷰 · 없는 작품일 때 보여 주는 화면"""
    return render_template("review_not_found.html"), 404


@reviews_bp.context_processor
def review_template_values():
    """리뷰 템플릿 어디서나 쓸 수 있는 값"""
    links = dict(LINKS)
    if has_route("products.register"):
        links["product_register"] = url_for("products.register")
    return {"links": links, "login_user": current_user()}


# 이전 상품 화면에서 쓰던 주소도 저장된 리뷰와 실제 작성 폼으로 연결한다.
@reviews_bp.get("/review_list.html")
@reviews_bp.get("/review_list_2.html")
def legacy_list():
    page = 2 if request.path == "/review_list_2.html" else 1
    return redirect(url_for("reviews.reviews", product=request.args.get("product", "flower-keyring"), page=page))


@reviews_bp.get("/review_write.html")
def legacy_write():
    return redirect(url_for("reviews.reg_review", product=request.args.get("product", "flower-keyring")))


# ---------- 리뷰 목록 ----------
@reviews_bp.route("/reviews")
def reviews():
    product_id = product_key(request.args.get("product"))  # 영문 ID로 와도 상품 이름으로
    product = load_product(product_id)
    if product is None:
        return not_found_page()

    filter_by = request.args.get("filter", "all")
    sort_by = request.args.get("sort", "latest")
    filter_by = filter_by if filter_by in FILTERS else "all"
    sort_by = sort_by if sort_by in SORTS else "latest"
    page = request.args.get("page", 1, type=int)

    all_reviews = DB.get_reviews(product_id)
    summary = summarize(all_reviews)

    shown = apply_filter_and_sort(all_reviews, filter_by, sort_by)
    page_count = max(1, ceil(len(shown) / PER_PAGE))
    page = min(max(page, 1), page_count)
    page_reviews = shown[(page - 1) * PER_PAGE: page * PER_PAGE]

    # 사진 리뷰 모아보기: 최근 사진 6장 (누르면 그 리뷰 상세로)
    photo_strip = []
    for review_id, review in all_reviews:
        for path in review.get("img_paths") or []:
            photo_strip.append({"src": static_url(path), "url": url_for("reviews.review_detail", review_id=review_id)})
    photo_strip = photo_strip[:6]

    # 필터 · 정렬 · 페이지를 바꿔도 나머지 선택은 그대로 유지
    def list_url(**changes):
        args = {"product": product_id, "filter": filter_by, "sort": sort_by, "page": 1}
        args.update(changes)
        if args["filter"] == "all":
            args.pop("filter")
        if args["sort"] == "latest":
            args.pop("sort")
        if args["page"] == 1:
            args.pop("page")
        return url_for("reviews.reviews", **args)

    write_url = url_for("reviews.reg_review", product=product_id) if current_user() else "#login-required"

    return render_template(
        "review_list.html",
        product=product,
        summary=summary,
        photo_strip=photo_strip,
        reviews=[review_view(i, r) for i, r in page_reviews],
        filter_by=filter_by,
        sort_by=sort_by,
        page=page,
        page_count=page_count,
        list_url=list_url,
        write_url=write_url,
    )


# ---------- 리뷰 작성 ----------
def render_write(product, form=None, errors=None, status=200):
    return render_template(
        "review_write.html",
        product=product,
        form=form or {},
        errors=errors or {},
        detail_options=DETAIL_OPTIONS,
        keywords=KEYWORDS,
        done_id=request.args.get("done"),
        list_url=url_for("reviews.reviews", product=product["id"]),
    ), status


@reviews_bp.route("/reg_review")
def reg_review():
    product_id = product_key(request.args.get("product"))  # 영문 ID로 와도 상품 이름으로
    product = load_product(product_id)
    if product is None:
        return not_found_page()
    if not current_user():
        return redirect(url_for("reviews.reviews", product=product_id) + "#login-required")
    return render_write(product)


def read_photos(errors):
    """올린 사진을 검사. 문제가 있으면 errors에 적고, 괜찮은 파일 목록을 돌려줌."""
    files = [f for f in request.files.getlist("photos") if f and f.filename]
    if len(files) > MAX_PHOTOS:
        errors["photos"] = f"사진은 최대 {MAX_PHOTOS}장까지 올릴 수 있어요."
        return []
    for f in files:
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        f.stream.seek(0, os.SEEK_END)
        size = f.stream.tell()
        f.stream.seek(0)
        if ext not in PHOTO_EXTENSIONS:
            errors["photos"] = "JPG, PNG, WebP 사진만 올릴 수 있어요."
        elif size > MAX_PHOTO_BYTES:
            errors["photos"] = "사진은 장당 5MB까지 올릴 수 있어요."
    return files


@reviews_bp.route("/submit_review", methods=["POST"])
def submit_review():
    product_id = product_key(request.form.get("product_id"))
    product = load_product(product_id)
    if product is None:
        return not_found_page()
    user_id = current_user()
    if not user_id:
        return redirect(url_for("reviews.reviews", product=product_id) + "#login-required")

    form = {
        "rating": request.form.get("rating", ""),
        "title": request.form.get("title", "").strip(),
        "content": request.form.get("content", "").strip(),
        "keywords": request.form.getlist("keywords"),
    }
    for name, _, _ in DETAIL_OPTIONS:
        form[name] = request.form.get(name, "")

    # 입력 검사: 문제가 있으면 빨간 안내 글씨와 함께 작성 화면을 다시 보여 줌.
    errors = {}
    if form["rating"] not in {"1", "2", "3", "4", "5"}:
        errors["rating"] = "별점을 선택해 주세요."
    if any(form[name] not in options for name, _, options in DETAIL_OPTIONS):
        errors["detail"] = "세부 평가를 모두 골라 주세요."
    if any(k not in KEYWORDS for k in form["keywords"]):
        errors["keywords"] = "목록에 있는 키워드만 고를 수 있어요."
    elif len(form["keywords"]) > MAX_KEYWORDS:
        errors["keywords"] = f"키워드는 최대 {MAX_KEYWORDS}개까지 고를 수 있어요."
    if not form["title"]:
        errors["title"] = "리뷰 제목을 입력해 주세요."
    elif len(form["title"]) > TITLE_MAX:
        errors["title"] = f"리뷰 제목은 {TITLE_MAX}자까지 쓸 수 있어요."
    if len(form["content"]) < CONTENT_MIN:
        errors["content"] = f"리뷰 내용을 {CONTENT_MIN}자 이상 써 주세요."
    elif len(form["content"]) > CONTENT_MAX:
        errors["content"] = f"리뷰 내용은 {CONTENT_MAX:,}자까지 쓸 수 있어요."
    photos = read_photos(errors)
    images, img_paths = {}, []
    if photos and not errors:
        try:
            images, img_paths = shrink_pictures(photos)  # 상품 사진과 같은 방식, 주소는 static/item-images/<ID>.jpg
        except ValueError as error:  # 커미션 화면과 같은 안내 ("<파일 이름> 파일을 사진으로 읽을 수 없어요.")
            errors["photos"] = str(error)

    if errors:
        return render_write(product, form, errors, status=400)

    # 사진을 먼저 Firebase에 넣고, 리뷰 저장에 실패하면 넣은 사진을 지움 (사진이 없으면 DB를 건드리지 않음)
    if images:
        DB.insert_item_images(images)
    try:
        review_id = DB.insert_review({
            "product_id": product_id,
            "user_id": user_id,
            "rating": int(form["rating"]),
            "detail": {name: form[name] for name, _, _ in DETAIL_OPTIONS},
            "keywords": form["keywords"],
            "title": form["title"],
            "content": form["content"],
            "img_paths": img_paths,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        })
    except Exception:
        if images:
            DB.delete_item_images(list(images))
        raise
    DB.give_ticket(user_id)  # 리뷰 미션 보상: 룰렛 뽑기권 1장

    # 저장 후에는 다른 주소로 보내서(새로고침해도 다시 저장되지 않게) 완료 모달을 띄움.
    return redirect(url_for("reviews.reg_review", product=product_id, done=review_id) + "#review-done")


# ---------- 리뷰 상세 ----------
@reviews_bp.route("/view_review_detail/<review_id>")
def review_detail(review_id):
    review = DB.get_review(review_id)
    if review is None:
        return not_found_page()
    product_id = product_key(review.get("product_id"))
    product = DB.get_product(product_id)
    product = product_view(product_id, product) if product else None

    item = review_view(review_id, review)
    photo_count = len(item["photos"])
    photo = min(max(request.args.get("photo", 1, type=int), 1), max(photo_count, 1))

    others = [review_view(i, r) for i, r in DB.get_reviews(product_id) if i != review_id]

    return render_template(
        "review_detail.html",
        review=item,
        product=product,
        photo=photo,
        photo_count=photo_count,
        rating_word=RATING_WORDS.get(item["rating"], ""),
        detail_options=DETAIL_OPTIONS,
        others=others[:3],
        other_count=len(others),
        list_url=url_for("reviews.reviews", product=product_id),
    )


# ---------- 다른 화면에서 쓰는 리뷰 요약 ----------
@reviews_bp.app_template_global("review_count")
def review_count(product):
    """다른 팀원 템플릿에서 실제 리뷰 수를 쓸 때: {{ review_count(product.id) }}"""
    return len(DB.get_reviews(product_key(product)))


@reviews_bp.get("/api/reviews/summary")
def review_summary():
    """상품 상세의 '리뷰 N' 숫자처럼 다른 화면에서 실제 리뷰 수를 쓸 때 부르는 주소
    예) /api/reviews/summary?product=linen → {"count": 3, "average": 4.7}"""
    product_id = product_key(request.args.get("product"))
    summary = summarize(DB.get_reviews(product_id)) if product_id else summarize([])
    return jsonify(count=summary["total"], average=summary["average"])


# ---------- 도움돼요 ----------
@reviews_bp.route("/reviews/<review_id>/helpful", methods=["POST"])
def helpful(review_id):
    review = DB.get_review(review_id)
    if review is None:
        return not_found_page()
    back = request.form.get("next", "")
    if not back.startswith("/") or back.startswith("//"):  # 다른 사이트로 보내는 주소는 막음
        back = url_for("reviews.review_detail", review_id=review_id)
    if not current_user():
        return redirect(url_for("reviews.reviews", product=product_key(review.get("product_id"))) + "#login-required")
    DB.toggle_helpful(review_id, current_user())
    return redirect(back)