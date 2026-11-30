"""깃든마켓 Flask 서버.

    pip install -r requirements.txt
    python backend/app.py      # 저장소 맨 위 폴더에서 실행, http://localhost:5000

backend/authentication/serviceAccountKey.json이 있으면 Firebase Realtime Database를,
없으면 backend/data/local_db.json을 저장소로 쓴다.

기능별 코드는 Blueprint 패키지로 나눈다. (상품: backend/products/)
화면(templates/)과 정적 파일(static/)은 팀원들과 같이 쓰므로 저장소 맨 위에 둔다.
"""

import os

from flask import Flask, abort, send_from_directory

from database import DBhandler
from products import bp as products_bp
from products.product_form import MAX_IMAGES

BACKEND = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BACKEND)  # 저장소 맨 위 폴더 (templates/, static/, 팀원들의 html)

# 아직 Flask에 연결되지 않은 팀원들의 정적 화면(상품 목록, 리뷰, 회원가입, 커미션, 로그인, 룰렛)을
# 서버에서도 그대로 열 수 있게 내보내는 범위
TEAM_FILE_DIRS = {"assets", "images", "css"}
TEAM_FILE_EXTENSIONS = {".html", ".css", ".js", ".svg", ".png", ".jpg", ".jpeg", ".webp"}


def create_app(test_config=None):
    app = Flask(
        __name__,
        template_folder=os.path.join(ROOT, "templates"),
        static_folder=os.path.join(ROOT, "static"),
    )
    app.config.update(
        MAX_CONTENT_LENGTH=(MAX_IMAGES * 5 + 2) * 1024 * 1024,
        FIREBASE_KEY=os.path.join(BACKEND, "authentication", "serviceAccountKey.json"),
        LOCAL_DB=os.path.join(BACKEND, "data", "local_db.json"),
        SEED_LOCAL_DB=True,
    )
    if test_config:
        app.config.update(test_config)

    db = app.config.get("DB") or DBhandler.from_config(app.config["FIREBASE_KEY"], app.config["LOCAL_DB"])
    app.config["DB"] = db
    if db.backend == "local" and app.config["SEED_LOCAL_DB"] and db.count_products() == 0:
        from products.seed_products import seed

        seed(db)

    app.register_blueprint(products_bp)
    register_team_pages(app)
    return app


def register_team_pages(app):
    @app.get("/")
    def home():
        # 상품 목록은 연수님 파트: 원본 product_list.html을 고치지 않고 그대로 보낸다.
        return send_from_directory(ROOT, "product_list.html")

    @app.get("/templates/<filename>")
    def team_template(filename):
        # templates/ 바로 아래의 정적 html(login.html, roulette.html)만 그대로 보낸다.
        if filename.endswith(".html"):
            return send_from_directory(os.path.join(ROOT, "templates"), filename)
        abort(404)

    @app.get("/<path:filename>")
    def team_file(filename):
        top = filename.split("/", 1)[0]
        extension = os.path.splitext(filename)[1].lower()
        allowed_place = ("/" not in filename) or top in TEAM_FILE_DIRS
        if allowed_place and extension in TEAM_FILE_EXTENSIONS:
            return send_from_directory(ROOT, filename)
        abort(404)


if __name__ == "__main__":
    application = create_app()
    print(f" * 저장소: {application.config['DB'].backend}")
    application.run(debug=True, port=5000)
