"""상품 등록 폼 검사와 사진 저장 (상품 파트, routes/products.py에서 사용)."""

import base64
import io
import os
import time
import uuid

from PIL import Image, ImageOps

from routes.product_seed import LEGACY_IDS

STATUSES = ["새 상품", "거의 새 상품", "사용감 있음"]

MAX_PRICE = 10_000_000
MAX_IMAGES = 5
MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

# static/js/trade-location-map.js의 캠퍼스 사각형과 같은 값
CAMPUS_SW = (37.5597, 126.9428)
CAMPUS_NE = (37.5682, 126.9515)

def validate_product(form, files, seller_id):
    """폼 값을 검사해서 (저장할 값, 사진, 오류 dict)를 돌려준다. 사진은 아직 저장하지 않는다.

    판매자 ID는 폼에서 받지 않고 로그인한 아이디(session["id"])를 쓴다.
    """
    errors = {}
    get = lambda name: (form.get(name) or "").strip()

    name = get("product_name")
    if not name:
        errors["product_name"] = "제목을 입력해 주세요."
    elif len(name) > 40:
        errors["product_name"] = "제목은 40자 이내로 적어 주세요."
    elif set(name) & set(".#$[]/"):
        # 상품 이름이 Firebase 키(item/<상품 이름>)가 되므로 키에 못 쓰는 글자는 받지 않는다.
        errors["product_name"] = "제목에는 . # $ [ ] / 를 쓸 수 없어요."
    elif name in LEGACY_IDS:
        # linen, vase 같은 이름은 리뷰·커미션 화면에서 예시 상품의 별칭으로 쓰인다.
        # 같은 이름으로 저장하면 별칭과 새 상품이 서로 바뀌어 열리므로 받지 않는다.
        errors["product_name"] = "이 제목은 예시 상품 주소로 쓰이고 있어요. 다른 제목을 입력해 주세요."

    price = None
    price_text = get("price").replace(",", "")
    if not price_text:
        errors["price"] = "가격을 입력해 주세요."
    elif not price_text.isdigit():
        errors["price"] = "가격은 0 이상의 숫자로 입력해 주세요."
    else:
        price = int(price_text)
        if price > MAX_PRICE:
            errors["price"] = "가격은 1,000만 원 이하로 입력해 주세요."

    address = get("address")
    if not address:
        errors["address"] = "거래 희망 장소를 입력하거나 지도에서 골라 주세요."
    elif len(address) > 100:
        errors["address"] = "거래 희망 장소는 100자 이내로 적어 주세요."

    address_detail = get("address_detail")
    if len(address_detail) > 50:
        errors["address_detail"] = "상세 위치는 50자 이내로 적어 주세요."

    lat, lng = _parse_location(get("lat"), get("lng"))
    if lat is False:
        errors["address"] = "지도에서 고른 위치가 캠퍼스 밖이에요. 다시 골라 주세요."
        lat = lng = None
    if lat is None:
        # 상세 위치는 지도 핀을 기준으로 적는 칸이라, 핀이 없으면 저장하지 않는다.
        address_detail = ""
        errors.pop("address_detail", None)

    status = get("status")
    if status not in STATUSES:
        errors["status"] = "상품 상태를 골라 주세요."

    description = get("description")
    if not description:
        errors["description"] = "상품 설명을 입력해 주세요."
    elif len(description) > 2000:
        errors["description"] = "상품 설명은 2,000자 이내로 적어 주세요."

    pictures = [file for file in files.getlist("picture") if file and file.filename]
    picture_error = _check_pictures(pictures)
    if picture_error:
        errors["picture"] = picture_error

    product = {
        "seller_id": seller_id,
        "name": name,
        "price": price,
        "address": address,
        "address_detail": address_detail,
        "lat": lat,
        "lng": lng,
        "status": status,
        "description": description,
        "commission": form.get("commission") == "1",
    }
    return product, pictures, errors


def _parse_location(lat_text, lng_text):
    """좌표가 없으면 (None, None), 캠퍼스 안이면 (lat, lng), 잘못되면 (False, False)."""
    if not lat_text and not lng_text:
        return None, None
    try:
        lat, lng = float(lat_text), float(lng_text)
    except ValueError:
        return False, False
    inside = CAMPUS_SW[0] <= lat <= CAMPUS_NE[0] and CAMPUS_SW[1] <= lng <= CAMPUS_NE[1]
    return (round(lat, 6), round(lng, 6)) if inside else (False, False)


def _check_pictures(pictures):
    if not pictures:
        return "사진을 1장 이상 올려 주세요."
    if len(pictures) > MAX_IMAGES:
        return f"사진은 최대 {MAX_IMAGES}장까지 올릴 수 있어요."
    for picture in pictures:
        if _extension(picture.filename) not in IMAGE_EXTENSIONS:
            return "사진은 JPG, PNG, WebP 파일만 올릴 수 있어요."
        head = picture.stream.read(16)
        picture.stream.seek(0, os.SEEK_END)
        size = picture.stream.tell()
        picture.stream.seek(0)
        if size > MAX_IMAGE_BYTES:
            return "사진은 한 장에 5MB 이하만 올릴 수 있어요."
        if not _looks_like_image(head):
            return f"{picture.filename} 파일을 사진으로 읽을 수 없어요."
    return None


def _extension(filename):
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


def _looks_like_image(head):
    return (
        head.startswith(b"\x89PNG\r\n\x1a\n")
        or head.startswith(b"\xff\xd8\xff")
        or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")
    )


# ---------- 사진: 줄여서 Firebase에 저장 ----------
# 사진 파일을 각자 컴퓨터(static/uploads)에 두면 다른 팀원은 볼 수 없다.
# 그래서 긴 쪽 1200px JPEG로 줄인 뒤 Firebase의 item_images/<사진 ID>에 base64로 저장하고,
# 상품(img_path, img_paths)에는 "static/item-images/<사진 ID>.jpg" 주소를 적는다.
# 이 주소는 routes/products.py가 DB에서 꺼내 보여 주므로, 리뷰·커미션 화면도 그대로 쓸 수 있다.

IMAGE_MAX_SIDE = 1200
IMAGE_QUALITY = 82
IMAGE_URL_PREFIX = "static/item-images/"


def shrink_pictures(pictures):
    """올린 사진들을 줄인 JPEG로 바꿔 {사진 ID: base64 문자열}과 상품에 적을 경로 목록을 돌려준다.

    사진으로 열 수 없는 파일이 있으면 ValueError를 낸다.
    """
    images, paths = {}, []
    for picture in pictures:
        try:
            with Image.open(picture.stream) as opened:
                opened = ImageOps.exif_transpose(opened)  # 휴대폰 사진의 회전 정보 반영
                if opened.mode in ("RGBA", "LA", "P"):
                    opened = opened.convert("RGBA")
                    canvas = Image.new("RGB", opened.size, "white")  # 투명한 부분은 흰 배경
                    canvas.paste(opened, mask=opened.getchannel("A"))
                    opened = canvas
                else:
                    opened = opened.convert("RGB")
                opened.thumbnail((IMAGE_MAX_SIDE, IMAGE_MAX_SIDE))
                buffer = io.BytesIO()
                opened.save(buffer, "JPEG", quality=IMAGE_QUALITY, optimize=True)
        except (OSError, Image.DecompressionBombError) as error:
            raise ValueError(f"{picture.filename} 파일을 사진으로 읽을 수 없어요.") from error
        image_id = uuid.uuid4().hex
        images[image_id] = base64.b64encode(buffer.getvalue()).decode("ascii")
        paths.append(f"{IMAGE_URL_PREFIX}{image_id}.jpg")
    return images, paths


# ---------- 폼 값 <-> Firebase item/<상품 이름> 칸 이름 ----------
# 예전부터 쓰던 칸: seller, price, addr, status, email, img_path
# 상품 등록에서 추가한 칸: addr_detail, lat, lng, description, commission, img_paths, created_at

def to_item(product):
    """폼에서 검사한 값을 Firebase에 저장할 모양으로 바꾼다. (빈 값은 저장하지 않는다)"""
    images = product.get("images") or []
    item = {
        "seller": product.get("seller_id"),
        "price": product.get("price"),
        "addr": product.get("address"),
        "status": product.get("status"),
        "email": product.get("email"),
        "img_path": images[0] if images else None,
        "addr_detail": product.get("address_detail"),
        "lat": product.get("lat"),
        "lng": product.get("lng"),
        "description": product.get("description"),
        "commission": bool(product.get("commission")),
        "img_paths": images,
        "category": product.get("category"),
        "review_count": product.get("review_count"),
        "created_at": product.get("created_at") or int(time.time() * 1000),
    }
    return {key: value for key, value in item.items() if value not in (None, "", [])}


def to_product(name, item):
    """item/<상품 이름>에 저장된 값을 템플릿에서 쓰는 이름으로 바꾼다. (예전 상품도 그대로 보인다)"""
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
        "description": item.get("description", ""),
        "commission": bool(item.get("commission")),
        "images": [image for image in images if image],
        "category": item.get("category", ""),
        "review_count": item.get("review_count") or 0,
        "created_at": item.get("created_at"),
    }
