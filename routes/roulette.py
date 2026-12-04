"""Flask 세션의 사용자별 룰렛 추첨과 방 배치."""

import random

from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from werkzeug.routing import BuildError

from database import DBhandler

DB = DBhandler()

roulette_bp = Blueprint("roulette", __name__)

# 바퀴 칸 순서. static/js/roulette.js의 wheel 배열과 순서가 같아야 한다. (None = 꽝)
WHEEL = ["tulip", None, "cushion", None, "window", None]
REWARD_NAMES = {"tulip": "튤립 화분", "cushion": "포근방석", "window": "햇살창문"}

# Flask 라우트가 있으면 그 주소, 없으면 정적 html 주소를 씀
def url_or(fallback, endpoint, **values):
    try:
        return url_for(endpoint, **values)
    except BuildError:
        return fallback

# 룰렛, 커미션 화면에서 다른 페이지로 가는 링크 (템플릿에서 바로 사용)
@roulette_bp.app_context_processor
def page_links():
    return {
        "home_url": url_or("/", "index"),
        "login_url": url_or("/templates/login.html", "auth.login"),
        "logout_url": url_or("/logout", "auth.logout"),
        "review_list_url": url_or("/review_list.html", "reviews.reviews", product="flower-keyring"),
    }


@roulette_bp.route("/roulette")
def page():
    user_id = session.get("id")
    return render_template(
        "roulette.html",
        user_id=user_id,
        tickets=DB.get_tickets(user_id) if user_id else 0,
    )


@roulette_bp.route("/api/roulette/spin", methods=["POST"])
def spin():
    user_id = session.get("id")
    if user_id is None:
        return jsonify({"error": "login_required", "message": "로그인이 필요해요."}), 401

    index = random.randrange(len(WHEEL))
    reward = WHEEL[index]
    result = DB.draw(user_id, reward)
    if result is None:
        return jsonify({"error": "no_ticket", "message": "뽑기권이 없어요.", "tickets": 0}), 400
    tickets, duplicate = result

    return jsonify({
        "index": index,
        "reward": reward,
        "rewardName": REWARD_NAMES.get(reward),
        "tickets": tickets,
        "duplicate": duplicate,
    }), 200

# 정적 주소(/templates/roulette.html)로 들어오면 /roulette 으로 이동
@roulette_bp.route("/templates/roulette.html")
def legacy():
    return redirect(url_for("roulette.page"))


@roulette_bp.after_request
def prevent_reward_cache(response):
    response.cache_control.no_store = True
    return response


@roulette_bp.get("/room")
def room():
    user_id = session.get("id")
    if user_id is None:
        return redirect(url_for("auth.login"))
    return render_template("character.html", user_id=user_id, room_state=DB.get_room_state(user_id))


@roulette_bp.get("/templates/character.html")
def legacy_room():
    item = request.args.get("item")
    return redirect(url_for("roulette.room", item=item if item in REWARD_NAMES else None))


@roulette_bp.get("/api/room")
def room_state():
    user_id = session.get("id")
    if user_id is None:
        return jsonify(error="login_required"), 401
    return jsonify(DB.get_room_state(user_id))


@roulette_bp.put("/api/room/items/<item_id>")
def place_item(item_id):
    user_id = session.get("id")
    if user_id is None:
        return jsonify(error="login_required"), 401
    payload = request.get_json(silent=True)
    if item_id not in REWARD_NAMES or not isinstance(payload, dict) or type(payload.get("equipped")) is not bool:
        return jsonify(error="invalid_placement"), 400
    state = DB.set_room_placement(user_id, item_id, payload["equipped"])
    if state is None:
        return jsonify(error="not_owned"), 403
    return jsonify(state)
