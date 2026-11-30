import os
import firebase_admin
from firebase_admin import credentials, db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KEY_PATH = os.path.join(BASE_DIR, "authentication", "serviceAccountKey.json")
DB_URL = "https://opensw-f8acb-default-rtdb.firebaseio.com/"

class DBhandler:
    def __init__(self):
        if not firebase_admin._apps:
            cred = credentials.Certificate(KEY_PATH)
            firebase_admin.initialize_app(cred, {"databaseURL": DB_URL})
        self.db = db.reference()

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