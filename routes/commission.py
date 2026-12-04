"""커미션 파트 라우트

| 주소                                   | 함수   | 내용                                             |
| -------------------------------------- | ------ | ------------------------------------------------ |
| GET  /commission/<상품 이름>           | form   | templates/commission_request.html                 |
| POST /commission/<상품 이름>           | create | 요청 저장 -> 같은 주소?done=1 로 이동 (완료 팝업)  |
| GET  /commission_request.html?product= | legacy | 예전 정적 주소(상품 상세의 버튼) -> 새 주소        |

상품: item/<상품 이름> (상품 담당이 저장한 값을 읽기만 함, commission 칸이 true인 작품만)
저장: commission/<자동 키> (user_id, product_name, seller_id, message, img_paths, created_at)
참고 이미지: static/uploads/commission/ (상품 사진과 같은 방식, git 제외)
"""

import os
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, abort, current_app, make_response, redirect, render_template, request, session, url_for

from database import DBhandler, is_valid_key
from routes.roulette import url_or

DB = DBhandler()

commission_bp = Blueprint("commission", __name__)

MAX_IMAGES = 3
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_MESSAGE = 1000
UPLOAD_DIR = "uploads/commission"

# 정적 화면에서 쓰던 프리뷰 상품 영문 id -> 상품 이름 (product-preview.js)
LEGACY_IDS = {
    "flower-keyring": "뜨개 꽃 키링",
    "linen": "린넨 스트링 파우치",
    "vase": "백유 미니 화병",
    "bookmark": "책장 그림 책갈피",
    "postcard": "식물 드로잉 엽서",
    "sunflower": "뜨개 해바라기 키링",
    "beads": "청록 비즈 팔찌",
}


# 커미션 요청 화면: 상품 확인 -> 화면 표시 (?done=1 이면 완료 팝업)
@commission_bp.route("/commission/<name>")
def form(name):
    item = _commission_item(name)
    completed = request.args.get("done") == "1"
    return _form_page(name, item, completed=completed, saved_message=_saved_message() if completed else "")


# 커미션 저장: 상품 확인 -> 로그인 확인 -> 입력 검사 -> 사진 저장 -> Firebase 저장 -> 완료 화면 이동
@commission_bp.route("/commission/<name>", methods=["POST"])
def create(name):
    item = _commission_item(name)

    user_id = session.get("id")
    if user_id is None:
        return _form_page(name, item, {"form": "로그인한 뒤 요청을 저장할 수 있어요."}, 401)

    message = (request.form.get("request_text") or "").strip()
    pictures = [file for file in request.files.getlist("ref_images") if file and file.filename]

    errors = {}
    if not message:
        errors["request_text"] = "요청사항을 입력해 주세요."
    elif len(message) > MAX_MESSAGE:
        errors["request_text"] = f"요청사항은 {MAX_MESSAGE:,}자 이내로 적어 주세요."
    picture_error = _check_pictures(pictures)
    if picture_error:
        errors["ref_images"] = picture_error
    if errors:
        return _form_page(name, item, errors, 400, message=message)

    img_paths = _save_pictures(pictures)
    try:
        commission_key = DB.insert_commission(user_id, name, item, message, img_paths)
    except Exception:
        _remove_pictures(img_paths)
        current_app.logger.exception("Firebase 커미션 저장 실패")
        return _form_page(name, item, {"form": "요청을 저장하지 못했어요. 잠시 뒤 다시 시도해 주세요."}, 500,
                          message=message)

    session["commission_key"] = commission_key # 완료 팝업에서 방금 쓴 요청을 다시 보여주기 위해
    return redirect(url_for("commission.form", name=name, done=1), 303)


# 정적 주소(/commission_request.html?product=)로 들어오면 /commission/<상품 이름> 으로 이동
@commission_bp.route("/commission_request.html")
def legacy():
    product = request.args.get("product") or ""
    return redirect(url_for("commission.form", name=LEGACY_IDS.get(product, product)))


# ---------- 도움 함수 ----------
# 커미션 가능한 상품이면 상품 정보 반환 : 없는 상품은 404, 커미션 불가 상품은 상품 상세로 이동
def _commission_item(name):
    item = DB.get_item_byname(name) if is_valid_key(name) else None
    if not isinstance(item, dict):
        abort(make_response(render_template(["product/product_not_found.html", "product_not_found.html"]), 404))
    if not item.get("commission"):
        abort(redirect(_detail_url(name)))
    return item

# 상품 상세 주소 찾기 : 등록된 라우트 -> 없으면 정적 주소
def _detail_url(name):
    url = url_or(None, "product_detail.view_item_detail", name=name)
    if url is None:
        url = url_or(None, "products.detail", product_id=name) 
    return url or f"/templates/product_detail.html?product={name}"

# DB의 사진 경로를 화면용 이미지 주소로 바꿈 (없으면 기본 이미지)
def _image_url(item):
    images = item.get("img_paths") or ([item["img_path"]] if item.get("img_path") else [])
    if isinstance(images, dict):  # Firebase는 리스트를 dict로 돌려줄 때
        images = [images[key] for key in sorted(images, key=int)]
    path = next((image for image in images if image), "")
    if path.startswith(("http://", "https://", "/")):
        return path
    if path.startswith("static/"):
        return url_for("static", filename=path.removeprefix("static/"))
    return url_for("static", filename="images/product-register/add-photo.svg")

# 완료 팝업에 보여줄 방금 저장한 요청 내용
def _saved_message():
    commission = DB.get_commission(session.pop("commission_key", None))
    if isinstance(commission, dict) and commission.get("user_id") == session.get("id"):
        return commission.get("message", "")
    return ""

# 커미션 요청 화면 만들기: 상품 정보, 오류 문구, 쓰던 글, 로그인 여부, 완료 여부를 템플릿에 넣음
def _form_page(name, item, errors=None, status=200, message="", completed=False, saved_message=""):
    price = item.get("price")
    product = {
        "name": name,
        "seller_id": item.get("seller", ""),
        "price_text": f"{int(price):,}원" if str(price or "").isdigit() else (price or ""),
        "image_url": _image_url(item),
        "detail_url": _detail_url(name),
    }
    return render_template(
        "commission_request.html",
        product=product,
        errors=errors or {},
        message=message,
        completed=completed,
        saved_message=saved_message,
        logged_in=session.get("id") is not None,
        max_images=MAX_IMAGES,
    ), status

# 참고 이미지 검사 (개수, 형식, 크기)
def _check_pictures(pictures):
    if len(pictures) > MAX_IMAGES:
        return f"참고 이미지는 최대 {MAX_IMAGES}장까지 올릴 수 있어요."
    for picture in pictures:
        if _extension(picture.filename) not in {"png", "jpg", "jpeg", "webp"}:
            return "사진은 JPG, PNG, WebP 파일만 올릴 수 있어요."
        head = picture.stream.read(16)
        picture.stream.seek(0, os.SEEK_END)
        size = picture.stream.tell()
        picture.stream.seek(0)
        if size > MAX_IMAGE_BYTES:
            return "사진은 한 장에 5MB 이하만 올릴 수 있어요."
        is_image = (head.startswith(b"\x89PNG\r\n\x1a\n") or head.startswith(b"\xff\xd8\xff")
                    or (head[:4] == b"RIFF" and head[8:12] == b"WEBP"))
        if not is_image:
            return f"{picture.filename} 파일을 사진으로 읽을 수 없어요."
    return None

# 파일 이름에서 확장자만 소문자로 꺼냄
def _extension(filename):
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

# 사진을 static/uploads/commission/ 에 새 이름으로 저장하고, DB에 넣을 경로 목록 반환
def _save_pictures(pictures):
    folder = Path(current_app.static_folder) / UPLOAD_DIR
    folder.mkdir(parents=True, exist_ok=True)
    saved = []
    for picture in pictures:
        extension = _extension(picture.filename)
        filename = f"{uuid4().hex}.{'jpg' if extension == 'jpeg' else extension}"
        picture.save(folder / filename)
        saved.append(f"static/{UPLOAD_DIR}/{filename}")
    return saved

# Firebase 저장이 실패했을 때 방금 저장한 사진 파일을 지움
def _remove_pictures(paths):
    for path in paths:
        (Path(current_app.static_folder) / path.removeprefix("static/")).unlink(missing_ok=True)
