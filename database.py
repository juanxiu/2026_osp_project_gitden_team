import os
import time

import firebase_admin
from firebase_admin import credentials, db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KEY_PATH = os.path.join(BASE_DIR, "authentication", "serviceAccountKey.json")
DB_URL = "https://opensw-f8acb-default-rtdb.firebaseio.com/"

# 리뷰 파트와 같이 쓰는 뽑기권 칸 이름: user/<아이디>/roulette_tickets
TICKET_FIELD = "roulette_tickets"

# Firebase 키(경로)에 쓸 수 없는 글자
FORBIDDEN_KEY_CHARS = set(".#$[]/")

def is_valid_key(key):
    return isinstance(key, str) and bool(key) and not (set(key) & FORBIDDEN_KEY_CHARS)


class DBhandler:
    def __init__(self):
        if not firebase_admin._apps:
            cred = credentials.Certificate(KEY_PATH)
            firebase_admin.initialize_app(cred, {"databaseURL": DB_URL})
        self.db = db.reference()

    # ---------- 상품 (커미션 화면은 읽기만) ----------
    # 상품 이름으로 상품 하나를 반환, 없으면 None
    def get_item_byname(self, name):
        if not is_valid_key(name):
            return None
        return self.db.child("item").child(name).get()

    # ---------- 뽑기권, 룰렛 ----------
    # user/<아이디>/roulette_tickets        남은 뽑기권 (리뷰 작성 +1, 룰렛 1회 −1)
    # user/<아이디>/room_items/<아이템 id>   true  (룰렛으로 얻은 내 방 아이템)
    # 남은 뽑기권 개수 (없으면 0)
    def get_tickets(self, user_id):
        if not is_valid_key(user_id):
            return 0
        value = self.db.child("user").child(user_id).child(TICKET_FIELD).get()
        return value if isinstance(value, int) and value > 0 else 0

    # 뽑기권 amount장 추가 (회원가입 지급, 리뷰 작성 보상)
    def add_tickets(self, user_id, amount=1):
        if not is_valid_key(user_id):
            return 0
        ref = self.db.child("user").child(user_id).child(TICKET_FIELD)
        return ref.transaction(lambda current: (current if isinstance(current, int) else 0) + amount)
        
    # 뽑기권이 있으면 1장 쓰고 True, 없으면 False
    def use_ticket(self, user_id):
        if not is_valid_key(user_id):
            return False
        ref = self.db.child("user").child(user_id).child(TICKET_FIELD)
        result = {"used": False}

        def decrease(current):
            # transaction은 값이 바뀌면 이 함수를 다시 부를 수 있어서 매번 초기화.
            result["used"] = False
            current = current if isinstance(current, int) else 0
            if current <= 0:
                return current
            result["used"] = True
            return current - 1

        ref.transaction(decrease)
        return result["used"]

    # 룰렛에서 당첨된 아이템 저장
    def add_room_item(self, user_id, item_id):
        if is_valid_key(user_id) and is_valid_key(item_id):
            self.db.child("user").child(user_id).child("room_items").child(item_id).set(True)

    # 가지고 있는 아이템 목록 
    def get_room_items(self, user_id):
        if not is_valid_key(user_id):
            return []
        items = self.db.child("user").child(user_id).child("room_items").get() or {}
        return sorted(key for key, owned in items.items() if owned)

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
        if self.user_exists(user_id):
            return False
        user_info = {
            "id": user_id,
            "pw": pw_hash,
            "email": email,
            "phone": phone
        }
        self.db.child("user").child(user_id).set(user_info)
        return True

    def get_user(self, user_id):
        """회원 정보 dict 반환, 없으면 None"""
        return self.db.child("user").child(user_id).get()
