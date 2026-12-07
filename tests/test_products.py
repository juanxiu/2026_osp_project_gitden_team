"""상품 파트 테스트 (상품 등록 · 등록 결과 · 상품 상세)

    python -m unittest discover tests

Firebase 대신 메모리 저장소를 쓰고, 로그인은 실제 /signup · /login 화면을 거친다.
"""
import io
import os
import re
import threading
import unittest
from functools import partial
from unittest.mock import Mock, patch
from urllib.parse import quote, quote_plus, unquote

from firebase_admin.db import Reference

from database import DBhandler

from PIL import Image


def _image_bytes(fmt, size=(1600, 900), color=(200, 120, 80)):
    buffer = io.BytesIO()
    Image.new("RGBA" if fmt == "PNG" else "RGB", size, color).save(buffer, fmt)
    return buffer.getvalue()


PNG = _image_bytes("PNG")
JPEG = _image_bytes("JPEG")


class MemoryUsers:
    """routes/auth.py가 쓰는 회원 저장소 대역 (tests/test_catalog_login.py와 같은 모양)"""

    def __init__(self):
        self.users = {}

    def user_exists(self, user_id):
        return user_id in self.users

    def insert_user(self, user_id, pw_hash, email, phone):
        if self.user_exists(user_id):
            return False
        self.users[user_id] = {"id": user_id, "pw": pw_hash}
        return True

    def claim_signup_gift(self, user_id):
        return False

    def get_user(self, user_id):
        return self.users.get(user_id)


class MemoryItems:
    """item/<상품 이름>, item_images/<사진 ID> 저장소 대역.
    확인과 저장을 한 잠금 안에서 해서 Firebase 트랜잭션처럼 동작한다."""

    def __init__(self):
        self.items = {}
        self.images = {}
        self.likes = {}
        self.lock = threading.Lock()

    def insert_item_images(self, images):
        self.images.update(images)

    # 관심 상품: user/<아이디>/likes/<상품 이름>
    def get_likes(self, user_id):
        return dict(self.likes.get(user_id, {}))

    def set_like(self, user_id, name, liked):
        likes = self.likes.setdefault(user_id, {})
        if liked:
            likes[name] = True
        else:
            likes.pop(name, None)
        return True

    def get_item_image(self, image_id):
        return self.images.get(image_id)

    def delete_item_images(self, image_ids):
        for image_id in image_ids:
            self.images.pop(image_id, None)

    def update_item_photos(self, name, paths):
        self.items[name].update(img_path=paths[0], img_paths=paths)
        return True

    def get_item_byname(self, name):
        return self.items.get(name)

    def item_duplicate_check(self, name):
        return name not in self.items

    def insert_item(self, name, item_info):
        with self.lock:
            if name in self.items:
                return False
            self.items[name] = item_info
            return True

    def get_items(self):
        return dict(self.items)


class ProductPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 각 파트 모듈은 import할 때 Firebase를 연다. (tests/test_catalog_login.py와 같은 방식)
        with patch("database.DBhandler"), patch("review_db.ReviewDB"):
            from app import app
        cls.app = app

    def setUp(self):
        self.client = self.app.test_client()
        self.users = MemoryUsers()
        self.items = MemoryItems()
        for target, fake in [("routes.auth.DB", self.users), ("routes.products.DB", self.items)]:
            patcher = patch(target, new=fake)
            patcher.start()
            self.addCleanup(patcher.stop)

    # ---------- 도움 함수 ----------

    def login(self, user_id="ewha_knit01"):
        password = "a-demo-password-123"
        self.client.post("/signup", data={"id": user_id, "pw": password, "pw_confirm": password,
                                          "email": "demo@example.test"})
        response = self.client.post("/login", data={"id": user_id, "pw": password})
        self.assertEqual(response.status_code, 302)

    def form(self, **overrides):
        data = {
            "product_name": "코바늘 컵받침",
            "price": "7000",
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

    def post(self, **overrides):
        return self.client.post("/products", data=self.form(**overrides), content_type="multipart/form-data")

    @staticmethod
    def created_name(response):
        """등록 후 이동한 주소(/item/<상품 이름>/result)에서 상품 이름을 꺼낸다."""
        return unquote(response.location.split("/")[2])

    # ---------- 리뷰 1: 한 서버에서 로그인 -> 상품 등록 ----------

    def test_login_and_product_register_run_on_the_same_app(self):
        self.assertEqual(self.client.get("/login").status_code, 200)
        self.login()
        page = self.client.get("/products/new").get_data(as_text=True)
        self.assertIn('value="ewha_knit01"', page)  # 판매자 ID = 로그인한 아이디
        self.assertNotIn("pg-modal is-open", page)

        response = self.post()
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.location, f"/item/{quote('코바늘 컵받침')}/result")
        self.assertEqual(self.items.items["코바늘 컵받침"]["seller"], "ewha_knit01")
        result = self.client.get(response.location).get_data(as_text=True)
        self.assertIn("7,000원", result)

    def test_register_needs_login(self):
        page = self.client.get("/products/new").get_data(as_text=True)
        self.assertIn("pg-modal is-open", page)
        self.assertIn('href="/login"', page)
        response = self.post()
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.items.items, {})

    def test_seller_comes_from_login_not_from_the_form(self):
        self.login("real_seller")
        self.post(seller_id="someone_else")
        self.assertEqual(self.items.items["코바늘 컵받침"]["seller"], "real_seller")

    # ---------- 리뷰 2: 등록 주소 · 예시 별칭 · 저장된 상품 이름 구분 ----------

    def test_product_named_new_opens_its_own_detail(self):
        self.login()
        response = self.post(product_name="new")
        self.assertEqual(response.location, "/item/new/result")
        result = self.client.get("/item/new/result").get_data(as_text=True)
        detail_link = 'href="/item/new"'
        self.assertIn(detail_link, result)
        detail = self.client.get("/item/new")
        self.assertEqual(detail.status_code, 200)
        self.assertIn("pg-price", detail.get_data(as_text=True))
        self.assertIn("data-product-form", self.client.get("/products/new").get_data(as_text=True))

    def test_sample_alias_names_cannot_be_registered(self):
        self.login()
        for alias in ["linen", "vase", "flower-keyring"]:
            response = self.post(product_name=alias)
            self.assertEqual(response.status_code, 400, alias)
            self.assertIn("예시 상품 주소로 쓰이고 있어요", response.get_data(as_text=True))
        self.assertEqual(self.items.items, {})

    def test_detail_links_pass_the_saved_name_to_reviews_and_commission(self):
        self.login()
        self.post(product_name="린넨 파우치 새 버전")
        page = self.client.get(f"/item/{quote('린넨 파우치 새 버전')}").get_data(as_text=True)
        self.assertIn(f"/reviews?product={quote_plus('린넨 파우치 새 버전')}", page)
        self.assertIn(f"/reg_review?product={quote_plus('린넨 파우치 새 버전')}", page)
        self.assertIn(f"/commission/{quote('린넨 파우치 새 버전')}", page)

    def test_old_detail_link_prefers_saved_item_then_sample_alias(self):
        self.login()
        self.post(product_name="수제 소이 캔들")
        location = self.client.get(f"/templates/product_detail.html?product={quote('수제 소이 캔들')}").location
        self.assertEqual(unquote(location), "/item/수제 소이 캔들")
        location = self.client.get("/templates/product_detail.html?product=linen").location
        self.assertEqual(unquote(location), "/item/린넨 스트링 파우치")

    # ---------- 리뷰 3: 같은 이름 동시 등록 ----------

    def test_concurrent_registrations_keep_the_first_product(self):
        self.login("first_seller")
        other = self.app.test_client()
        password = "a-demo-password-123"
        other.post("/signup", data={"id": "second_seller", "pw": password, "pw_confirm": password,
                                    "email": "b@example.test"})
        other.post("/login", data={"id": "second_seller", "pw": password})

        # 두 요청이 모두 중복 확인을 통과한 뒤 저장하는 순서를 만든다.
        barrier = threading.Barrier(2)
        original_check = self.items.item_duplicate_check

        def slow_check(name):
            result = original_check(name)
            barrier.wait(timeout=5)
            return result

        responses = {}
        with patch.object(self.items, "item_duplicate_check", side_effect=slow_check):
            def send(key, client):
                with self.app.app_context():
                    responses[key] = client.post("/products", data=self.form(),
                                                 content_type="multipart/form-data")
            threads = [threading.Thread(target=send, args=("a", self.client)),
                       threading.Thread(target=send, args=("b", other))]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

        codes = sorted(response.status_code for response in responses.values())
        self.assertEqual(codes, [303, 409])
        winner = next(key for key, response in responses.items() if response.status_code == 303)
        saved = self.items.items["코바늘 컵받침"]
        self.assertEqual(saved["seller"], "first_seller" if winner == "a" else "second_seller")
        # 진 쪽이 올린 사진은 지우고, 이긴 상품의 사진 2장만 남는다.
        self.assertEqual(len(self.items.images), 2)
        self.assertEqual(sorted(self.items.images), sorted(p.split("/")[-1][:-4] for p in saved["img_paths"]))

    def test_sequential_duplicate_is_409(self):
        self.login()
        self.assertEqual(self.post().status_code, 303)
        response = self.post()
        self.assertEqual(response.status_code, 409)
        self.assertIn("이미 등록된 상품명이에요", response.get_data(as_text=True))

    # ---------- 등록 검사 ----------

    def test_invalid_fields_show_errors_under_each_field(self):
        self.login()
        cases = [
            ("product_name", "", "제목을 입력해 주세요."),
            ("price", "-5", "0 이상의 숫자"),
            ("price", "99999999", "1,000만 원 이하"),
            ("status", "중고", "상품 상태를 골라 주세요."),
            ("lat", "37.70", "캠퍼스 밖"),
            ("description", "", "상품 설명을 입력해 주세요."),
            ("product_name", "머그 v1.0", "쓸 수 없어요"),
        ]
        for field, value, message in cases:
            with self.subTest(field=field, value=value):
                response = self.post(**{field: value})
                page = response.get_data(as_text=True)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, page)
                self.assertIn("사진을 다시 선택해 주세요.", page)
        self.assertEqual(self.items.items, {})

    def test_invalid_pictures(self):
        self.login()
        cases = [
            ([], "사진을 1장 이상"),
            ([(io.BytesIO(PNG), f"{i}.png") for i in range(6)], "최대 5장"),
            ([(io.BytesIO(PNG), "a.gif")], "JPG, PNG, WebP"),
            ([(io.BytesIO(b"not an image at all"), "fake.png")], "사진으로 읽을 수 없어요"),
            ([(io.BytesIO(PNG + b"\x00" * (5 * 1024 * 1024)), "big.png")], "5MB 이하"),
        ]
        for pictures, message in cases:
            with self.subTest(message=message):
                response = self.post(picture=pictures)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.get_data(as_text=True))

    def test_saved_fields_and_detail_page(self):
        self.login()
        self.post()
        saved = self.items.items["코바늘 컵받침"]
        self.assertEqual(saved["addr"], "이화여자대학교 아산공학관")
        self.assertEqual(saved["addr_detail"], "1층 로비")
        self.assertEqual((saved["lat"], saved["lng"]), (37.56653, 126.94843))
        self.assertIs(saved["commission"], True)
        self.assertTrue(saved["img_path"].startswith("static/item-images/"))
        self.assertEqual(saved["img_path"], saved["img_paths"][0])
        self.assertEqual(len(saved["img_paths"]), 2)

        detail = self.client.get(f"/item/{quote('코바늘 컵받침')}").get_data(as_text=True)
        self.assertIn("data-detail-map", detail)
        self.assertIn("커미션 신청하기", detail)
        self.assertIn("1 / 2", detail)

    def test_photos_are_shared_through_firebase_and_shrunk(self):
        self.login()
        self.post(picture=[(io.BytesIO(PNG), "wide.png"), (io.BytesIO(_image_bytes("JPEG", (800, 3000))), "tall.jpg")])
        saved = self.items.items["코바늘 컵받침"]
        # 다른 팀원 컴퓨터에도 같은 사진이 보이도록 파일이 아니라 Firebase(item_images)에 저장한다.
        self.assertEqual(len(self.items.images), 2)
        for path, expected_size in zip(saved["img_paths"], [(1200, 675), (320, 1200)]):
            response = self.client.get("/" + path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "image/jpeg")
            self.assertIn("immutable", response.headers["Cache-Control"])
            with Image.open(io.BytesIO(response.data)) as image:
                self.assertEqual(image.size, expected_size)
        detail = self.client.get(f"/item/{quote('코바늘 컵받침')}").get_data(as_text=True)
        self.assertIn('src="/' + saved["img_path"] + '"', detail)

    def test_unknown_or_bad_image_ids_are_404(self):
        for url in ["/static/item-images/" + "0" * 32 + ".jpg", "/static/item-images/not-an-id.jpg"]:
            self.assertEqual(self.client.get(url).status_code, 404, url)
        # 일반 static 파일은 그대로 나온다.
        self.assertEqual(self.client.get("/static/css/product.css").status_code, 200)

    def test_picture_that_is_not_really_an_image(self):
        self.login()
        broken = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64  # 머리만 PNG인 깨진 파일
        response = self.post(picture=[(io.BytesIO(broken), "broken.png")])
        self.assertEqual(response.status_code, 400)
        self.assertIn("사진으로 읽을 수 없어요", response.get_data(as_text=True))
        self.assertEqual((self.items.items, self.items.images), ({}, {}))

    def test_without_pin_detail_location_is_not_saved(self):
        self.login()
        self.post(lat="", lng="", address_detail="2층 창가", commission="0")
        saved = self.items.items["코바늘 컵받침"]
        self.assertNotIn("lat", saved)
        self.assertNotIn("addr_detail", saved)
        detail = self.client.get(f"/item/{quote('코바늘 컵받침')}").get_data(as_text=True)
        self.assertIn("위치를 고르지 않았어요", detail)
        self.assertNotIn("커미션 신청하기", detail)

    def test_old_item_without_new_fields_still_shows(self):
        self.items.items["예전 상품"] = {"seller": "old_seller", "price": 12000, "addr": "학관",
                                       "status": "새 상품", "img_path": "static/uploads/old.jpg"}  # 예전 방식 사진 경로
        detail = self.client.get(f"/item/{quote('예전 상품')}").get_data(as_text=True)
        self.assertIn("12,000원", detail)
        self.assertIn("/static/uploads/old.jpg", detail)

    def test_too_large_upload_shows_the_product_form_only_for_products(self):
        self.login()
        huge = PNG + b"\x00" * (27 * 1024 * 1024)
        response = self.post(picture=[(io.BytesIO(huge), "huge.png")])
        self.assertEqual(response.status_code, 413)
        self.assertIn("사진 용량이 너무 커요", response.get_data(as_text=True))

    def test_user_text_is_escaped(self):
        self.login()
        response = self.post(product_name="<img src=x onerror=alert(1)>")
        page = self.client.get(response.location).get_data(as_text=True)
        self.assertNotIn("<img src=x onerror=alert(1)>", page)

    def test_missing_product_is_404(self):
        for url in ["/item/nope", "/item/nope/result", "/api/products/nope"]:
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_api_lists_saved_products_newest_first(self):
        self.login()
        self.post(product_name="첫 번째")
        self.post(product_name="두 번째")
        data = self.client.get("/api/products").get_json()
        self.assertEqual([product["name"] for product in data[:2]], ["두 번째", "첫 번째"])
        self.assertEqual(data[0]["url"], f"/item/{quote('두 번째')}")

    # ---------- 상세의 구매하기 · 관심 담기 ----------

    def test_logged_out_buy_and_heart_ask_for_login(self):
        self.add_items(2)
        page = self.client.get(f"/item/{quote('작품 00')}").get_data(as_text=True)
        self.assertIn('href="#login-modal"\n                >구매하기', page)
        self.assertNotIn("data-like=", page)
        self.assertEqual(self.client.post(f"/item/{quote('작품 00')}/like").status_code, 401)

    def test_logged_in_heart_saves_like_and_buy_opens_notice(self):
        self.add_items(2)
        self.login()
        url = f"/item/{quote('작품 00')}"
        page = self.client.get(url).get_data(as_text=True)
        self.assertIn('href="#buy-modal"', page)
        self.assertIn("구매 기능은 준비 중이에요", page)
        self.assertNotIn('href="#login-modal" aria-label="관심', page)
        self.assertIn('data-like="작품 00" aria-pressed="false"', page)

        response = self.client.post(url + "/like", json={"liked": True})
        self.assertEqual(response.get_json(), {"liked": True})
        self.assertEqual(self.items.likes["ewha_knit01"], {"작품 00": True})
        page = self.client.get(url).get_data(as_text=True)
        self.assertEqual(page.count('data-like="작품 00" aria-pressed="true"'), 2)  # 사진 위 · 구매 버튼 옆

        self.assertEqual(self.client.post(url + "/like").get_json(), {"liked": False})  # 다시 누르면 빼기
        self.assertEqual(self.items.likes["ewha_knit01"], {})
        self.assertEqual(self.client.post(f"/item/{quote('없는 작품')}/like").status_code, 404)

    def test_detail_review_tab_counts_saved_reviews(self):
        """리뷰를 등록하면 상품 상세의 '리뷰 N'에 바로 반영된다. (예전에는 늘 0)"""
        self.add_items(1)
        saved = {}

        class Reviews:
            def get_reviews(self, product_name=None):
                return [(key, review) for key, review in saved.items() if review["product_id"] == product_name]

            def get_product(self, name):
                return {"name": name, "seller": "maker", "price": 1000, "category": "작품", "image": ""}

            def insert_review(self, data):
                key = f"-R{len(saved)}"
                saved[key] = data
                return key

            def give_ticket(self, user_id, amount=1):
                return amount

        patcher = patch("routes.reviews.DB", new=Reviews())
        patcher.start()
        self.addCleanup(patcher.stop)
        url = f"/item/{quote('작품 00')}"
        self.assertIn("리뷰 0</label>", self.client.get(url).get_data(as_text=True))

        self.login()
        response = self.client.post("/submit_review", data={
            "product_id": "작품 00", "rating": "5", "color": "사진과 같아요", "size": "사진과 같아요",
            "finish": "꼼꼼해요", "title": "좋아요", "content": "색감이 예쁘고 마감이 꼼꼼해서 만족해요.",
        })
        self.assertEqual(response.status_code, 302, response.get_data(as_text=True)[:300])
        page = self.client.get(url).get_data(as_text=True)
        self.assertIn("리뷰 1</label>", page)
        self.assertIn("작품 00의 리뷰 1개를 볼 수 있어요.", page)

    # ---------- 상품 목록(/)의 두 묶음 ----------

    def catalog(self, url="/"):
        html = self.client.get(url).get_data(as_text=True)
        sections = {}
        for key in ["desk", "bag"]:
            start = html.index(f'id="{key}"')
            end = html.index("</section>", start)
            part = html[start:end]
            sections[key] = {
                "names": re.findall(r"<h3>(.*?)</h3>", part),
                "pages": re.findall(r'aria-label="[^"]*?(\d+)페이지"', part),
                "current": re.findall(r'aria-current="page">(\d+)<', part),
            }
        return sections

    def add_items(self, count):
        for number in range(count):
            self.items.items[f"작품 {number:02d}"] = {
                "seller": "maker", "price": (number * 7 % 10 + 1) * 1000, "addr": "정문",
                "status": "새 상품", "img_path": "", "created_at": 1000 + number,
            }

    def test_catalog_shows_every_product_in_both_sections_with_their_own_pages(self):
        self.add_items(8)  # 6개씩 → 2페이지
        first = self.catalog()
        second = self.catalog("/?desk=2&bag=2")
        for key in ["desk", "bag"]:
            self.assertEqual(first[key]["pages"], ["1", "2"])
            shown = first[key]["names"] + second[key]["names"]
            self.assertEqual(sorted(shown), sorted(self.items.items), key)
        # 책상 위: 최신순, 가방: 낮은 가격순
        self.assertEqual(first["desk"]["names"][0], "작품 07")
        prices = [self.items.items[name]["price"] for name in first["bag"]["names"] + second["bag"]["names"]]
        self.assertEqual(prices, sorted(prices))

    def test_catalog_pages_move_independently(self):
        self.add_items(8)
        page = self.catalog("/?bag=2")
        self.assertEqual((page["desk"]["current"], page["bag"]["current"]), (["1"], ["2"]))
        html = self.client.get("/?bag=2").get_data(as_text=True)
        self.assertIn('href="/?bag=2&amp;desk=2#desk"', html)  # 책상을 넘겨도 가방 2페이지는 유지

    def test_catalog_with_few_or_no_products(self):
        page = self.catalog("/?desk=abc&bag=99")
        self.assertEqual((page["desk"]["names"], page["desk"]["pages"]), ([], []))
        self.assertIn("아직 등록된 작품이 없어요", self.client.get("/").get_data(as_text=True))
        self.login()
        self.post()
        page = self.catalog()
        self.assertEqual(page["desk"]["names"], ["코바늘 컵받침"])  # 방금 올린 상품이 바로 보임
        self.assertEqual(page["bag"]["names"], ["코바늘 컵받침"])


class ItemTransactionTests(unittest.TestCase):
    """database.py의 insert_item이 Firebase 트랜잭션 재시도에서 먼저 저장된 상품을 지키는지 확인한다.
    (tests/test_roulette_rewards.py와 같은 방식)"""

    def setUp(self):
        self.db = DBhandler.__new__(DBhandler)
        self.db.db = Mock(spec=Reference)
        self.item = self.db.db.child.return_value.child.return_value

    def simulate(self, initial, *newer_snapshots):
        snapshots = iter(newer_snapshots)
        self.item.get.return_value = initial, "initial-etag"
        self.item.transaction.side_effect = partial(Reference.transaction, self.item)

        def compare_and_set(expected_etag, candidate):
            try:
                return False, next(snapshots), "new-etag"
            except StopIteration:
                return True, candidate, "saved-etag"

        self.item.set_if_unchanged.side_effect = compare_and_set

    def test_new_name_is_saved(self):
        self.simulate(None)
        self.assertTrue(self.db.insert_item("새 상품", {"seller": "me"}))
        self.assertEqual(self.item.set_if_unchanged.call_args.args[1], {"seller": "me"})

    def test_name_saved_by_another_request_first_is_kept(self):
        # 이 요청이 비어 있는 것을 본 뒤, 다른 요청이 먼저 저장했다.
        self.simulate(None, {"seller": "winner"})
        self.assertFalse(self.db.insert_item("새 상품", {"seller": "loser"}))
        self.assertEqual(self.item.set_if_unchanged.call_count, 1)

    def test_existing_name_is_not_written(self):
        self.simulate({"seller": "winner"})
        self.assertFalse(self.db.insert_item("새 상품", {"seller": "loser"}))
        self.item.set_if_unchanged.assert_not_called()

    def test_invalid_key_is_rejected(self):
        self.assertFalse(self.db.insert_item("a/b", {"seller": "me"}))

    def test_item_images_are_written_and_removed_in_one_update(self):
        images = self.db.db.child.return_value
        self.db.insert_item_images({"a" * 32: "QUJD", "b" * 32: "REVG"})
        images.update.assert_called_once_with({"a" * 32: "QUJD", "b" * 32: "REVG"})
        images.update.reset_mock()
        self.db.delete_item_images(["a" * 32])
        images.update.assert_called_once_with({"a" * 32: None})  # Firebase에서 null은 삭제
        self.db.db.child.assert_called_with("item_images")


if __name__ == "__main__":
    unittest.main()


class PhotoMigrationTests(unittest.TestCase):
    """예전 static/uploads 사진을 Firebase item_images로 옮기는 스크립트 (routes/product_migrate.py)"""

    def setUp(self):
        import tempfile
        from routes import product_migrate
        self.migrate = product_migrate.migrate
        self.static = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.static, "uploads"))
        for name, data in [("a.jpg", JPEG), ("b.png", PNG)]:
            with open(os.path.join(self.static, "uploads", name), "wb") as f:
                f.write(data)
        self.db = MemoryItems()
        self.db.items = {
            "예전 상품": {"seller": "a", "img_path": "static/uploads/a.jpg", "img_paths": ["static/uploads/a.jpg", "static/uploads/b.png"]},
            "img_path만 있는 상품": {"seller": "b", "img_path": "static/uploads/b.png"},
            "다른 컴퓨터 상품": {"seller": "c", "img_path": "static/uploads/없는파일.jpg"},
            "새 방식 상품": {"seller": "d", "img_path": "static/item-images/" + "1" * 32 + ".jpg"},
            "예시 상품": {"seller": "e", "img_path": "static/images/product-list/linen.png"},
        }
        self.before = {name: dict(item) for name, item in self.db.items.items()}

    def tearDown(self):
        import shutil
        shutil.rmtree(self.static, ignore_errors=True)

    def test_dry_run_changes_nothing(self):
        lines = []
        ready, missing = self.migrate(self.db, apply=False, static_dir=self.static, out=lines.append)
        self.assertEqual(sorted(name for name, *_ in ready), ["img_path만 있는 상품", "예전 상품"])
        self.assertEqual([name for name, _ in missing], ["다른 컴퓨터 상품"])
        self.assertEqual((self.db.items, self.db.images), (self.before, {}))
        self.assertIn("--apply", lines[-1])

    def test_apply_moves_local_photos_to_firebase(self):
        self.migrate(self.db, apply=True, static_dir=self.static, out=lambda line: None)
        moved = self.db.items["예전 상품"]
        self.assertEqual(len(moved["img_paths"]), 2)
        self.assertTrue(all(p.startswith("static/item-images/") for p in moved["img_paths"]))
        self.assertEqual(moved["img_path"], moved["img_paths"][0])
        self.assertTrue(self.db.items["img_path만 있는 상품"]["img_path"].startswith("static/item-images/"))
        self.assertEqual(len(self.db.images), 3)  # 2장 + 1장
        for key in ["다른 컴퓨터 상품", "새 방식 상품", "예시 상품"]:
            self.assertEqual(self.db.items[key], self.before[key], key)  # 그대로
        # 두 번 실행해도 다시 옮기지 않음
        ready, _ = self.migrate(self.db, apply=True, static_dir=self.static, out=lambda line: None)
        self.assertEqual(ready, [])
        self.assertEqual(len(self.db.images), 3)
