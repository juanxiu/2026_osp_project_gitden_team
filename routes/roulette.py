"""룰렛 파트 라우트

| 주소                          | 함수   | 내용                                         |
| ----------------------------- | ------ | -------------------------------------------- |
| GET  /roulette                | page   | templates/roulette.html                       |
| POST /api/roulette/spin       | spin   | 뽑기권 1장 차감 -> 서버에서 결과 추첨 -> JSON   |
| GET  /templates/roulette.html | legacy | 예전 정적 주소 -> /roulette                    |

로그인한 사용자 아이디는 session["id"] (로그인 파트가 넣는 값, 리뷰 파트와 같은 이름)
뽑기권:  user/<아이디>/roulette_tickets (리뷰를 쓰면 리뷰 파트가 +1)
아이템:  user/<아이디>/room_items/<id> (룰렛에서 당첨된 아이템)
"""

import random

from flask import Blueprint, jsonify, redirect, render_template, session, url_for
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
        "review_list_url": url_or("/review_list.html", "reviews.reviews"),
    }


@roulette_bp.route("/roulette")
def page():
    user_id = session.get("id")
    return render_template(
        "roulette.html",
        user_id=user_id,
        tickets=DB.get_tickets(user_id) if user_id else 0,
    )

# 로그인 확인 -> 뽑기권 차감 -> 추첨 -> 아이템 저장 -> 결과 응답
@roulette_bp.route("/api/roulette/spin", methods=["POST"])
def spin():
    user_id = session.get("id")
    if user_id is None:
        return jsonify({"error": "login_required", "message": "로그인이 필요해요."}), 401

    if not DB.use_ticket(user_id):
        return jsonify({"error": "no_ticket", "message": "뽑기권이 없어요.", "tickets": 0}), 400

    index = random.randrange(len(WHEEL))
    reward = WHEEL[index]
    if reward:
        DB.add_room_item(user_id, reward)

    return jsonify({
        "index": index,
        "reward": reward,
        "rewardName": REWARD_NAMES.get(reward),
        "tickets": DB.get_tickets(user_id),
    }), 200

# 정적 주소(/templates/roulette.html)로 들어오면 /roulette 으로 이동
@roulette_bp.route("/templates/roulette.html")
def legacy():
    return redirect(url_for("roulette.page"))
