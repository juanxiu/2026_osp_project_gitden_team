import os

from flask import Flask, abort, make_response, redirect, render_template, request, send_from_directory, session, url_for

from routes.commission import commission_bp
from routes.roulette import roulette_bp
from routes.reviews import reviews_bp
from routes.auth import auth_bp
from routes.products import catalog_sections, liked_ids, products_bp

ROOT = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
# The shared catalog HTML lives at the repository root.
app.jinja_loader.searchpath.append(ROOT)

app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "gitden-dev-key")
app.config["MAX_CONTENT_LENGTH"] = 26 * 1024 * 1024

# 각 팀원은 routes/의 자기 담당 파일에서 작업한다.
app.register_blueprint(roulette_bp)     # 오늘의 룰렛
app.register_blueprint(commission_bp)   # 커미션 요청
app.register_blueprint(auth_bp)
app.register_blueprint(reviews_bp)
app.register_blueprint(products_bp)     # 상품 등록·결과·상세

# Flask 라우트 없이 정적 html로 남아 있는 화면과 그 파일들(assets/ 등)을 그대로 보내 줌
TEAM_FILE_DIRS = {"assets", "images", "css"}
TEAM_FILE_EXTENSIONS = {".html", ".css", ".js", ".svg", ".png", ".jpg", ".jpeg", ".webp"}


@app.route("/")
def index():
    liked = liked_ids()
    response = make_response(render_template(
        "product_list.html",
        show_signup_gift=session.pop("show_signup_gift", False),
        sections=catalog_sections(request.args, liked),  # 상품 묶음 (상품 파트)
        liked=liked,
    ))
    response.cache_control.no_store = True
    return response


@app.get("/product_list.html")
def catalog_file():
    return redirect(url_for("index"))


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
    app.run(debug=True, port=int(os.environ.get("PORT", "5000")))
