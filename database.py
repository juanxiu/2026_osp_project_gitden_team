import os
import time

import firebase_admin
from firebase_admin import credentials, db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KEY_PATH = os.path.join(BASE_DIR, "authentication", "serviceAccountKey.json")
DB_URL = "https://opensw-f8acb-default-rtdb.firebaseio.com/"
EMULATOR_DB_URL = "https://demo-gitden-default-rtdb.firebaseio.com/"

TICKET_FIELD = "roulette_tickets"
SIGNUP_TICKETS = 3

# Firebase 키(경로)에 쓸 수 없는 글자
FORBIDDEN_KEY_CHARS = set(".#$[]/")

def is_valid_key(key):
    return isinstance(key, str) and bool(key) and not (set(key) & FORBIDDEN_KEY_CHARS)


class _SkipUpdate(Exception):
    """트랜잭션 재시도에서 선행 조건을 충족하지 않으면 쓰기를 중단한다."""


def _update_if_allowed(ref, update):
    try:
        return ref.transaction(update)
    except _SkipUpdate:
        return None


def database_root():
    try:
        app = firebase_admin.get_app()
    except ValueError:
        local_emulator = os.environ.get("FIREBASE_DATABASE_EMULATOR_HOST")
        database_url = EMULATOR_DB_URL if local_emulator else os.getenv("FIREBASE_DATABASE_URL", DB_URL)
        credential = None
        if not local_emulator and not os.getenv("GOOGLE_APPLICATION_CREDENTIALS") and os.path.isfile(KEY_PATH):
            credential = credentials.Certificate(KEY_PATH)
        app = firebase_admin.initialize_app(credential, {"databaseURL": database_url})
    return db.reference(app=app)


class DBhandler:
    def __init__(self):
        self.db = database_root()

    # ---------- 상품 (상품 담당이 저장, 커미션·리뷰 화면은 읽기만) ----------
    # item/<상품 이름>
    #   seller, price, addr, status, email, img_path
    #   + addr_detail, lat, lng, description, commission, img_paths, created_at
    # 상품 이름으로 상품 하나를 반환, 없으면 None
    def get_item_byname(self, name):
        if not is_valid_key(name):
            return None
        return self.db.child("item").child(name).get()

    def item_duplicate_check(self, name):
        """등록 가능한 상품 이름이면 True, 이미 있으면 False"""
        return self.get_item_byname(name) is None

    def insert_item(self, name, item_info):
        """같은 이름이 없을 때만 저장한다. 저장하면 True, 이미 있으면 False.

        확인과 저장을 한 트랜잭션에서 하므로, 같은 이름을 동시에 등록해도 한 건만 성공하고
        먼저 저장된 상품은 덮어쓰지 않는다.
        """
        if not is_valid_key(name):
            return False

        def create(current):
            if current is not None:
                raise _SkipUpdate
            return item_info

        return _update_if_allowed(self.db.child("item").child(name), create) is not None

    # 등록된 상품 전체 {상품 이름: 상품 정보} (없으면 빈 dict)
    # ---------- 관심 상품 (user/<아이디>/likes/<상품 이름>: true) ----------
    def get_likes(self, user_id):
        if not is_valid_key(user_id):
            return {}
        likes = self.db.child("user").child(user_id).child("likes").get()
        return likes if isinstance(likes, dict) else {}

    def set_like(self, user_id, name, liked):
        if not (is_valid_key(user_id) and is_valid_key(name)):
            return False
        ref = self.db.child("user").child(user_id).child("likes").child(name)
        if liked:
            ref.set(True)
        else:
            ref.delete()
        return True

    def get_items(self):
        return self.db.child("item").get() or {}

    # 상품 사진: item_images/<사진 ID> = 줄인 JPEG의 base64 문자열
    # (상품과 따로 두어서 상품 목록을 읽을 때 사진까지 내려받지 않음)
    def insert_item_images(self, images):
        if images:
            self.db.child("item_images").update(images)

    def get_item_image(self, image_id):
        if not is_valid_key(image_id):
            return None
        return self.db.child("item_images").child(image_id).get()

    def update_item_photos(self, name, paths):
        """상품의 사진 주소만 바꾼다. (예전 사진을 item_images로 옮길 때, routes/product_migrate.py)"""
        if not is_valid_key(name) or not paths:
            return False
        self.db.child("item").child(name).update({"img_path": paths[0], "img_paths": paths})
        return True

    def delete_item_images(self, image_ids):
        if image_ids:
            self.db.child("item_images").update({image_id: None for image_id in image_ids})

    # ---------- 뽑기권, 룰렛, 내 방 ----------
    def get_tickets(self, user_id):
        if not is_valid_key(user_id):
            return 0
        value = self.db.child("user").child(user_id).child(TICKET_FIELD).get()
        return value if type(value) is int and value > 0 else 0

    def draw(self, user_id, reward):
        """한 번의 트랜잭션에서 차감과 당첨을 저장하고 (잔액, 중복 여부)를 반환한다."""
        duplicate = False

        def spend(user):
            nonlocal duplicate
            balance = user.get(TICKET_FIELD) if isinstance(user, dict) else None
            if type(balance) is not int or balance <= 0:
                raise _SkipUpdate
            updated = {**user, TICKET_FIELD: balance - 1}
            if reward is not None:
                items = user.get("room_items") or {}
                duplicate = bool(items.get(reward))
                updated["room_items"] = {**items, reward: True}
            return updated

        saved = _update_if_allowed(self.db.child("user").child(user_id), spend)
        return (saved[TICKET_FIELD], duplicate) if saved is not None else None

    @staticmethod
    def _room_state(user):
        user = user or {}
        owned = sorted(key for key, value in (user.get("room_items") or {}).items() if value)
        placed = user.get("room_equipped") or {}
        return {"owned": owned, "equipped": [key for key in owned if placed.get(key)]}

    def get_room_state(self, user_id):
        return self._room_state(self.get_user(user_id))

    def set_room_placement(self, user_id, item_id, equipped):
        """소유 여부를 확인하고 배치를 저장한다. 소유하지 않은 경우 None을 반환한다."""
        def place(user):
            if not user or not (user.get("room_items") or {}).get(item_id):
                raise _SkipUpdate
            placed = dict(user.get("room_equipped") or {})
            if equipped:
                placed[item_id] = True
            else:
                placed.pop(item_id, None)
            return {**user, "room_equipped": placed}

        saved = _update_if_allowed(self.db.child("user").child(user_id), place)
        return self._room_state(saved) if saved is not None else None

    # ---------- 커미션 요청 ----------
    # commission/<자동 키>  user_id, product_name, seller_id, message, img_paths, created_at
    # 커미션 요청 저장 후 자동 생성된 키 반환
    def insert_commission(self, user_id, item_name, item, message, img_paths):
        commission_info = {
            "user_id": user_id,
            "product_name": item_name,
            "seller_id": item.get("seller", ""),
            "message": message,
            "img_paths": img_paths,
            "created_at": int(time.time() * 1000),
        }
        commission_info = {key: value for key, value in commission_info.items() if value not in (None, "", [])}
        return self.db.child("commission").push(commission_info).key

    # 커미션 요청 하나 읽기 (완료 팝업에서 사용, 없거나 잘못된 키면 None)
    def get_commission(self, commission_key):
        if not is_valid_key(commission_key):
            return None
        return self.db.child("commission").child(commission_key).get()

    # 전체 커미션 요청 {자동 키: 요청 정보} (없으면 빈 dict)
    def get_commissions(self):
        return self.db.child("commission").get() or {}

    # 특정 판매자가 받은 커미션 요청만
    def get_commissions_by_seller(self, seller_id):
        return {key: value for key, value in self.get_commissions().items()
                if isinstance(value, dict) and value.get("seller_id") == seller_id}
    # ---------- 회원 (auth) ----------
    def user_exists(self, user_id):
        """ID가 이미 있으면 True"""
        return self.db.child("user").child(user_id).get() is not None

    def insert_user(self, user_id, pw_hash, email, phone):
        """회원 저장: 이미 있는 ID면 False, 저장하면 True"""
        user_info = {
            "id": user_id,
            "pw": pw_hash,
            "email": email,
            "phone": phone,
            TICKET_FIELD: SIGNUP_TICKETS,
            "signup_gift_pending": True,
        }

        def create(current):
            if current is not None:
                raise _SkipUpdate
            return user_info

        return _update_if_allowed(self.db.child("user").child(user_id), create) is not None

    def claim_signup_gift(self, user_id):
        """처음 로그인한 탭만 가입 선물 안내를 표시하도록 한다."""
        def claim(pending):
            if pending is not True:
                raise _SkipUpdate
            return False

        pending = self.db.child("user").child(user_id).child("signup_gift_pending")
        return _update_if_allowed(pending, claim) is not None

    def get_user(self, user_id):
        """회원 정보 dict 반환, 없으면 None"""
        return self.db.child("user").child(user_id).get()
