"""깃든마켓 Flask 서버

    pip install flask firebase-admin
    python app.py          # 저장소 맨 위 폴더에서 실행, http://127.0.0.1:5000

Firebase 키: authentication/serviceAccountKey.json  (git에 올리지 않는다)
기능별 라우트는 routes/ 폴더의 Blueprint로 나눈다. 팀원은 자기 파트 파일만 만들고 아래에서 등록한다.
"""

import os
import secrets

from flask import Flask, abort, send_from_directory

from routes.commission import commission_bp
from routes.roulette import roulette_bp

ROOT = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024 

# 각 팀원은 routes/의 자기 담당 파일에서 작업한다.
app.register_blueprint(roulette_bp)     # 오늘의 룰렛
app.register_blueprint(commission_bp)   # 커미션 요청

# Flask 라우트 없이 정적 html로 남아 있는 화면과 그 파일들(assets/ 등)을 그대로 보내 줌
TEAM_FILE_DIRS = {"assets", "images", "css"}
TEAM_FILE_EXTENSIONS = {".html", ".css", ".js", ".svg", ".png", ".jpg", ".jpeg", ".webp"}


@app.route("/")
def index():
    return send_from_directory(ROOT, "product_list.html")


# Flask 라우트 없이 정적 html로 남아 있는 화면과 그 파일들(assets/ 등)을 위함
@app.route("/templates/<filename>")
def team_template(filename):
    # templates/ 바로 아래의 정적 html(login.html 등)
    if filename.endswith(".html"):
        return send_from_directory(os.path.join(ROOT, "templates"), filename)
    abort(404)

@app.route("/<path:filename>")
def team_file(filename):
    top = filename.split("/", 1)[0]
    extension = os.path.splitext(filename)[1].lower()
    if (("/" not in filename) or top in TEAM_FILE_DIRS) and extension in TEAM_FILE_EXTENSIONS:
        return send_from_directory(ROOT, filename)
    abort(404)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=True)
