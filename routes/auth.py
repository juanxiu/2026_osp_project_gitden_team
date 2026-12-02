import hashlib
import hmac
import re

from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for
from database import DBhandler
from functools import wraps

DB = DBhandler()

auth_bp = Blueprint("auth", __name__)

ID_PATTERN = re.compile(r"^[A-Za-z0-9_]{4,20}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LOGIN_ERROR = "아이디 또는 비밀번호가 일치하지 않습니다."


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("id") is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("id"):
        return redirect(url_for("index"))

    if request.method == "POST":
        user_id = request.form.get("id", "")
        password = request.form.get("pw", "")
        valid_id = user_id and not any(char in user_id for char in "/.#$[]")
        user = DB.get_user(user_id) if valid_id else None
        password_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
        stored_hash = user.get("pw") if user else None

        if isinstance(stored_hash, str) and hmac.compare_digest(stored_hash, password_hash):
            session.clear()
            session["id"] = user_id
            if DB.claim_signup_gift(user_id):
                session["show_signup_gift"] = True
            return redirect(url_for("index"))

        return render_template("auth/login.html", error=LOGIN_ERROR, form={"id": user_id}), 401

    return render_template("auth/login.html")

@auth_bp.get("/api/session")
def session_info():
    user_id = session.get("id")
    href = url_for("auth.logout" if user_id else "auth.login")
    response = jsonify(id=user_id, href=href)
    response.cache_control.no_store = True
    return response

@auth_bp.get("/templates/login.html")
def legacy_login():
    return redirect(url_for("auth.login"))

@auth_bp.get("/signup.html")
def legacy_signup():
    return redirect(url_for("auth.signup"))

@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if session.get("id"):
        return redirect(url_for("index"))

    if request.method == "POST":
        data = request.form
        errors = validate_signup(data)
        if errors:
            return render_template("auth/signup.html", errors=errors, form=data), 400
        
        pw_hash = hashlib.sha256(data["pw"].encode("utf-8")).hexdigest()
        if DB.insert_user(data["id"], pw_hash, data["email"].strip(), data.get("phone", "").strip()):
            flash(data["id"], "signup_done")
            return redirect(url_for("auth.login"))
        errors = {"id": "이미 사용 중인 아이디입니다."}
        return render_template("auth/signup.html", errors=errors, form=data), 400
    
    return render_template("auth/signup.html")

@auth_bp.route("/check_id")
def check_id():
    user_id = request.args.get("id", "")
    if not ID_PATTERN.fullmatch(user_id):
        return jsonify({"available": False, "message": "아이디는 영문·숫자·밑줄 4~20자로 입력해 주세요."})
    if DB.user_exists(user_id):
        return jsonify({"available": False, "message": "이미 사용 중인 아이디입니다."})
    return jsonify({"available": True, "message": "사용 가능한 아이디입니다."})

def validate_signup(form):
    errors = {}
    user_id = form.get("id", "")
    pw = form.get("pw", "")
    pw_confirm = form.get("pw_confirm", "")
    email = form.get("email", "").strip()
    phone = form.get("phone", "").strip()

    if not ID_PATTERN.fullmatch(user_id):
        errors["id"] = "아이디는 영문·숫자·밑줄 4~20자로 입력해 주세요."
    elif DB.user_exists(user_id):
        errors["id"] = "이미 사용 중인 아이디입니다."
    
    if not 15 <= len(pw) <= 64:
        errors["pw"] = "비밀번호는 15~64자로 입력해 주세요."
    if pw != pw_confirm:
        errors["pw_confirm"] = "비밀번호가 일치하지 않습니다."
    
    if not email:
        errors["email"] = "이메일을 입력해 주세요."
    elif not EMAIL_PATTERN.fullmatch(email):
        errors["email"] = "이메일 형식이 올바르지 않습니다."

    if phone and not re.fullmatch(r"[0-9]{10,11}", phone):
        errors["phone"] = "'-' 없이 숫자 10~11자리로 입력해 주세요."

    return errors
