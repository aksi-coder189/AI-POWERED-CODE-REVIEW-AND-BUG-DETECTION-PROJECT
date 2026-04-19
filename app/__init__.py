"""Flask application factory."""
import os
from flask import Flask, render_template
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from dotenv import load_dotenv

from app.models import db
from app.routes import api
from app.auth.routes import auth

load_dotenv()
migrate = Migrate()
jwt     = JWTManager()


def create_app(config_name: str = "default") -> Flask:
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )

    # ── Config ─────────────────────────────────────────────────────────────────
    app.config["SECRET_KEY"]                = os.getenv("SECRET_KEY", "dev-secret")
    app.config["JWT_SECRET_KEY"]            = os.getenv("JWT_SECRET_KEY", "jwt-dev-secret")
    app.config["SQLALCHEMY_DATABASE_URI"]   = os.getenv("DATABASE_URL", "sqlite:///dev.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["UPLOAD_FOLDER"]             = os.getenv("UPLOAD_FOLDER", "uploads")
    app.config["MAX_CONTENT_LENGTH"]        = int(os.getenv("MAX_CONTENT_LENGTH", 10 * 1024 * 1024))

    # ── Extensions ──────────────────────────────────────────────────────────────
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # ── Blueprints ──────────────────────────────────────────────────────────────
    app.register_blueprint(auth)
    app.register_blueprint(api)

    # ── Ensure directories ──────────────────────────────────────────────────────
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs("ml/models", exist_ok=True)

    # ── SPA shell ───────────────────────────────────────────────────────────────
    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def index(path):
        return render_template("index.html")

    return app
