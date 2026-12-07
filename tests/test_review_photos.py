"""리뷰 사진 테스트 (상품 사진과 같은 Firebase item_images에 저장해 팀원 모두 같은 사진을 보는지)

    python -m unittest discover tests

Firebase 대신 메모리 저장소를 쓰고, 로그인은 session에 아이디를 직접 넣는다.
"""
import base64
import io
import os
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from app import app
from routes import products, review_migrate, reviews
from review_db import SAMPLE_PRODUCTS


def image_bytes(fmt="JPEG", size=(2400, 1600)):
    buffer = io.BytesIO()
    Image.new("RGBA" if fmt == "PNG" else "RGB", size, (230, 180, 40)).save(buffer, fmt)
    return buffer.getvalue()


class MemoryReviews:
    """review_db.ReviewDB 대역"""

    def __init__(self):
        self.reviews, self.images, self.tickets = {}, {}, {}

    def insert_review(self, data):
        review_id = f"r{len(self.reviews) + 1}"
        self.reviews[review_id] = dict(data)
        return review_id

    def get_reviews(self, product_name=None):
        return [(i, r) for i, r in self.reviews.items()
                if product_name is None or r.get("product_id") == product_name]

    def get_review(self, review_id):
        return self.reviews.get(review_id)

    def update_review_photos(self, review_id, paths):
        self.reviews[review_id]["img_paths"] = paths
        return True

    def insert_item_images(self, images):
        self.images.update(images)

    def get_item_image(self, image_id):  # 상품 파트의 /static/item-images/ 주소가 부르는 값
        return self.images.get(image_id)

    def delete_item_images(self, image_ids):
        for image_id in image_ids:
            self.images.pop(image_id, None)

    def give_ticket(self, user_id, amount=1):
        self.tickets[user_id] = self.tickets.get(user_id, 0) + amount

    def get_product(self, name):
        info = SAMPLE_PRODUCTS.get(name)
        return {"name": name, "seller": info["seller"], "price": "12,000원",
                "category": info["category"], "image": info["img_path"]} if info else None


PRODUCT = "뜨개 해바라기 키링"
FORM = {
    "product_id": PRODUCT, "rating": "5", "color": "사진과 같아요", "size": "생각보다 작아요",
    "finish": "꼼꼼해요", "title": "너무 예쁜 키링이에요", "content": "친구한테 선물했더니 친구가 너무 좋아해요!",
}


class ReviewPhotoTest(unittest.TestCase):
    def setUp(self):
        self.db = MemoryReviews()
        for module in (reviews, products):  # 사진은 리뷰가 저장하고 상품 파트 주소가 보여 줌
            patcher = patch.object(module, "DB", self.db)
            patcher.start()
            self.addCleanup(patcher.stop)
        app.config["TESTING"] = True
        self.client = app.test_client()
        with self.client.session_transaction() as sess:
            sess["id"] = "student04"

    def submit(self, *photos):
        data = dict(FORM, photos=[(io.BytesIO(b), name) for b, name in photos])
        return self.client.post("/submit_review", data=data, content_type="multipart/form-data")

    def test_photos_are_saved_in_firebase_and_shown_to_everyone(self):
        response = self.submit((image_bytes(), "bag.jpg"), (image_bytes("PNG"), "bag.png"))
        self.assertEqual(response.status_code, 302)
        review = self.db.reviews["r1"]
        self.assertEqual(len(review["img_paths"]), 2)
        self.assertEqual(len(self.db.images), 2)
        self.assertEqual(self.db.tickets, {"student04": 1})

        # 다른 사람(로그인 안 한 새 브라우저)도 같은 사진을 볼 수 있음
        other = app.test_client()
        path = review["img_paths"][0]
        self.assertTrue(path.startswith("static/item-images/"))
        photo = other.get("/" + path)
        self.assertEqual(photo.status_code, 200)
        self.assertEqual(photo.mimetype, "image/jpeg")
        with Image.open(io.BytesIO(photo.data)) as opened:
            self.assertLessEqual(max(opened.size), 1200)  # 긴 쪽 1200px로 줄어듦

        detail = other.get("/view_review_detail/r1").get_data(as_text=True)
        self.assertIn("/static/item-images/", detail)
        listing = other.get("/reviews", query_string={"product": PRODUCT}).get_data(as_text=True)
        self.assertIn("/static/item-images/", listing)

    def test_review_without_photo(self):
        self.assertEqual(self.submit().status_code, 302)
        self.assertEqual(self.db.reviews["r1"]["img_paths"], [])
        self.assertEqual(self.db.images, {})

    def test_file_that_is_not_really_an_image_is_rejected(self):
        response = self.submit((b"not an image", "fake.jpg"))
        self.assertEqual(response.status_code, 400)
        self.assertIn("fake.jpg 파일을 사진으로 읽을 수 없어요.", response.get_data(as_text=True))
        self.assertEqual(self.db.reviews, {})
        self.assertEqual(self.db.images, {})

    def test_photos_are_removed_when_review_save_fails(self):
        with patch.object(self.db, "insert_review", side_effect=RuntimeError("firebase down")):
            app.config["PROPAGATE_EXCEPTIONS"] = False
            try:
                self.submit((image_bytes(), "bag.jpg"))
            finally:
                app.config["PROPAGATE_EXCEPTIONS"] = None
        self.assertEqual(self.db.images, {})

    def test_unknown_or_bad_image_ids_are_404(self):
        self.assertEqual(self.client.get("/static/item-images/" + "a" * 32 + ".jpg").status_code, 404)
        self.db.images["b" * 32] = "not base64!!"
        self.assertEqual(self.client.get("/static/item-images/" + "b" * 32 + ".jpg").status_code, 404)


class ReviewMigrateTest(unittest.TestCase):
    def setUp(self):
        self.db = MemoryReviews()
        self.static = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.static, "uploads", "review"))
        with open(os.path.join(self.static, "uploads", "review", "old.jpg"), "wb") as f:
            f.write(image_bytes())
        self.db.reviews = {
            "here": {"title": "내 컴퓨터 사진", "img_paths": ["uploads/review/old.jpg"]},
            "gone": {"title": "다른 컴퓨터 사진", "img_paths": ["uploads/review/missing.jpg"]},
            "done": {"title": "이미 옮김", "img_paths": ["static/item-images/" + "c" * 32 + ".jpg"]},
        }

    def test_dry_run_changes_nothing(self):
        ready, missing = review_migrate.migrate(self.db, static_dir=self.static, out=lambda *_: None)
        self.assertEqual([r[0] for r in ready], ["here"])
        self.assertEqual([m[0] for m in missing], ["gone"])
        self.assertEqual(self.db.reviews["here"]["img_paths"], ["uploads/review/old.jpg"])
        self.assertEqual(self.db.images, {})

    def test_apply_moves_local_photos_to_firebase(self):
        review_migrate.migrate(self.db, apply=True, static_dir=self.static, out=lambda *_: None)
        (path,) = self.db.reviews["here"]["img_paths"]
        image_id = path.removeprefix("static/item-images/").removesuffix(".jpg")
        self.assertIn(image_id, self.db.images)
        base64.b64decode(self.db.images[image_id], validate=True)
        self.assertEqual(self.db.reviews["gone"]["img_paths"], ["uploads/review/missing.jpg"])


if __name__ == "__main__":
    unittest.main()
