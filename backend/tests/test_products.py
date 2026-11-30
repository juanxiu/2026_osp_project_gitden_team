"""상품 파트 테스트:  python -m pytest backend -q"""

import io
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from database import DBhandler, FirebaseStore, LocalStore  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


@pytest.fixture
def app(tmp_path):
    static = tmp_path / "static"
    application = create_app({
        "TESTING": True,
        "FIREBASE_CONFIG": str(tmp_path / "none.json"),
        "LOCAL_DB": str(tmp_path / "db.json"),
    })
    application.static_folder = str(static)
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def valid_form(**overrides):
    data = {
        "seller_id": "ewha_maker",
        "product_name": "코바늘 컵받침",
        "price": "7000",
        "category": "패브릭",
        "address": "이화여자대학교 아산공학관",
        "address_detail": "1층 로비",
        "lat": "37.56653",
        "lng": "126.94843",
        "status": "새 상품",
        "description": "면사로 뜬 컵받침이에요.\n두 장 한 세트예요.",
        "commission": "1",
        "picture": [(io.BytesIO(PNG), "a.png"), (io.BytesIO(JPEG), "b.jpg")],
    }
    data.update(overrides)
    return data


def post(client, **overrides):
    return client.post("/products", data=valid_form(**overrides), content_type="multipart/form-data")


# ---------- 목록 ----------

def test_list_shows_seeded_products(client):
    page = client.get("/").get_data(as_text=True)
    assert "린넨 스트링 파우치" in page
    assert "16,000원" in page
    assert "/products/linen" in page
    assert "책상 위 작은 물건" in page


def test_list_paginates_and_searches(client):
    for index in range(6):
        assert post(client, product_name=f"테스트 작품 {index}").status_code == 303
    first = client.get("/").get_data(as_text=True)
    assert 'aria-label="2페이지"' in first  # 7 + 6 = 13개 → 3페이지
    assert "테스트 작품 5" in first  # 최신순

    found = client.get("/?q=키링").get_data(as_text=True)
    assert "‘키링’ 검색 결과" in found
    assert "뜨개 해바라기 키링" in found and "린넨 스트링 파우치" not in found

    empty = client.get("/?q=없는단어").get_data(as_text=True)
    assert "찾는 작품이 없어요" in empty

    assert client.get("/?page=999").status_code == 200


# ---------- 등록 ----------

def test_register_form_renders(client):
    page = client.get("/products/new").get_data(as_text=True)
    assert 'enctype="multipart/form-data"' in page
    assert 'name="category"' in page
    assert 'type="submit"' in page


def test_create_product_saves_everything(client, app):
    response = post(client)
    assert response.status_code == 303
    result_url = response.headers["Location"]
    product_id = result_url.split("/")[2]

    product = app.config["DB"].get_product(product_id)
    assert product["name"] == "코바늘 컵받침"
    assert product["price"] == 7000
    assert product["commission"] is True
    assert product["lat"] == 37.56653 and product["lng"] == 126.94843
    assert product["address_detail"] == "1층 로비"
    assert len(product["images"]) == 2
    for image in product["images"]:
        assert os.path.exists(os.path.join(app.static_folder, image))

    result = client.get(result_url).get_data(as_text=True)
    assert "코바늘 컵받침" in result and "7,000원" in result and "지도 핀 저장됨" in result

    detail = client.get(f"/products/{product_id}").get_data(as_text=True)
    assert "data-detail-map" in detail
    assert "커미션 신청하기" in detail
    assert f"/commission_request.html?product={product_id}" in detail
    assert "1 / 2" in detail


def test_product_without_pin_or_commission(client, app):
    response = post(client, lat="", lng="", commission="0", address_detail="")
    product_id = response.headers["Location"].split("/")[2]
    detail = client.get(f"/products/{product_id}").get_data(as_text=True)
    assert "data-detail-map" not in detail
    assert "지도에서 위치를 고르지 않았어요" in detail
    assert "커미션 신청하기" not in detail
    assert "lat" not in app.config["DB"].store.get("products", product_id)


@pytest.mark.parametrize("field, value, message", [
    ("product_name", "", "제목을 입력해 주세요."),
    ("price", "-5", "0 이상의 숫자"),
    ("price", "99999999", "1,000만 원 이하"),
    ("category", "무기", "카테고리를 골라 주세요."),
    ("seller_id", "a b", "판매자 ID는"),
    ("status", "중고", "상품 상태를 골라 주세요."),
    ("lat", "37.70", "캠퍼스 밖"),
    ("description", "", "상품 설명을 입력해 주세요."),
])
def test_invalid_fields_rerender_form(client, app, field, value, message):
    before = app.config["DB"].count_products()
    response = post(client, **{field: value})
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert message in page
    assert "입력한 내용을 다시 확인해 주세요." not in page  # 화면 위 안내 상자 대신 칸 아래에 보여 준다.
    assert f'id="{field if field != "lat" else "address"}-error">' in page
    assert "사진을 다시 선택해 주세요." in page
    assert app.config["DB"].count_products() == before
    if field != "product_name":
        assert 'value="코바늘 컵받침"' in page  # 입력한 값은 남아 있다.


@pytest.mark.parametrize("pictures, message", [
    ([], "사진을 1장 이상"),
    ([(io.BytesIO(PNG), f"{i}.png") for i in range(6)], "최대 5장"),
    ([(io.BytesIO(PNG), "a.gif")], "JPG, PNG, WebP"),
    ([(io.BytesIO(b"not an image at all"), "fake.png")], "사진으로 읽을 수 없어요"),
    ([(io.BytesIO(PNG + b"\x00" * (5 * 1024 * 1024)), "big.png")], "5MB 이하"),
])
def test_invalid_pictures(client, pictures, message):
    response = post(client, picture=pictures)
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)


def test_request_too_large_shows_form(client):
    huge = PNG + b"\x00" * (28 * 1024 * 1024)
    response = post(client, picture=[(io.BytesIO(huge), "huge.png")])
    assert response.status_code == 413
    assert "사진 용량이 너무 커요" in response.get_data(as_text=True)


def test_detail_location_needs_pin(client, app):
    response = post(client, lat="", lng="", address_detail="2층 창가")
    product_id = response.headers["Location"].split("/")[2]
    assert "address_detail" not in app.config["DB"].store.get("products", product_id)


def test_register_page_has_login_modal_and_inline_errors(client):
    page = client.get("/products/new").get_data(as_text=True)
    assert "data-login-modal" in page and "/templates/login.html" in page
    assert "novalidate" in page
    assert 'id="product_name-error" hidden' in page
    assert "pg-form-alert" not in page


def test_user_text_is_escaped(client):
    response = post(client, product_name="<script>alert(1)</script>")
    page = client.get(response.headers["Location"]).get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


# ---------- 상세 · 404 · API · 예전 주소 ----------

def test_detail_and_related(client):
    page = client.get("/products/flower-keyring").get_data(as_text=True)
    assert "뜨개 꽃 키링" in page and "8,000원" in page
    assert "리뷰 6" in page
    assert "/products/sunflower" in page  # 같은 카테고리(키링)가 관련 상품에 먼저 나온다.
    assert page.index("/products/sunflower") < page.index("같이 보면 좋은 상품") + 2000


def test_missing_product_is_404(client):
    for url in ["/products/nope", "/products/nope/result"]:
        response = client.get(url)
        assert response.status_code == 404
        assert "상품을 찾을 수 없어요" in response.get_data(as_text=True)
    assert client.get("/api/products/nope").status_code == 404


def test_api_matches_preview_format(client):
    data = client.get("/api/products/linen").get_json()
    assert data["name"] == "린넨 스트링 파우치"
    assert data["price"] == "16,000원"
    assert data["seller"] == "linen_sori"
    assert data["image"].startswith("/static/product/images/")


def test_legacy_links_still_work(client):
    assert client.get("/product_list.html").headers["Location"] == "/"
    location = client.get("/templates/product_detail.html?product=vase").headers["Location"]
    assert location == "/products/vase"
    assert client.get("/templates/product_register.html").headers["Location"] == "/products/new"
    assert client.get("/templates/login.html").status_code == 200
    assert client.get("/review_list.html").status_code == 200
    assert client.get("/assets/heart.svg").status_code == 200
    # 서버 코드와 데이터는 밖으로 내보내지 않는다.
    for url in ["/app.py", "/database.py", "/data/local_db.json", "/authentication/firebase_auth.example.json",
                "/templates/product/product_list.html", "/backend/app.py", "/static/../backend/app.py", "/.git/config"]:
        assert client.get(url).status_code == 404, url


# ---------- Firebase 저장소 ----------

class FakeResponse:
    def __init__(self, value):
        self._value = value

    def val(self):
        return self._value


class FakeRef:
    """pyrebase database()처럼 child().get()/set()/push()를 흉내 낸다."""

    def __init__(self, tree, path=()):
        self.tree, self.path = tree, path

    def child(self, key):
        return FakeRef(self.tree, self.path + (key,))

    def _node(self, create=False):
        node = self.tree
        for key in self.path:
            if key not in node:
                if not create:
                    return None
                node[key] = {}
            node = node[key]
        return node

    def get(self):
        from collections import OrderedDict
        node = self._node()
        return FakeResponse(OrderedDict(node) if isinstance(node, dict) else node)

    def set(self, value):
        FakeRef(self.tree, self.path[:-1])._node(create=True)[self.path[-1]] = value

    def push(self, value):
        key = f"-Nfake{len(self._node(create=True)):04d}"
        self._node()[key] = value
        return {"name": key}


def test_firebase_store_uses_pyrebase_api():
    store = FirebaseStore.__new__(FirebaseStore)
    store.db = FakeRef({})
    db = DBhandler(store)
    assert db.backend == "firebase"

    product_id = db.insert_product({"name": "테스트", "price": 1000, "lat": None, "images": ["a.png"]})
    assert product_id.startswith("-Nfake")
    assert "lat" not in store.db.tree["products"][product_id]  # None은 저장하지 않는다.
    assert db.get_product(product_id)["name"] == "테스트"
    assert db.get_products()[0]["id"] == product_id
    assert db.get_product("../x") is None


def test_local_store_roundtrip(tmp_path):
    db = DBhandler(LocalStore(str(tmp_path / "x" / "db.json")))
    first = db.insert_product({"name": "A", "created_at": 1})
    second = db.insert_product({"name": "B", "created_at": 2})
    assert [p["id"] for p in db.get_products()] == [second, first]
    db.insert_product({"name": "C"}, product_id="fixed")
    assert db.get_product("fixed")["name"] == "C"
