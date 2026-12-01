import os
from flask import Flask, send_from_directory

from routes.auth import auth_bp

ROOT = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "gitden-dev-key")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

app.register_blueprint(auth_bp)

@app.route("/")
def index():
    return send_from_directory(ROOT, "product_list.html")

if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", "5000")))