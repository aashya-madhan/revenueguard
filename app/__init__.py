from flask import Flask
from flask_login import LoginManager
from app.config import Config

login_manager = LoginManager()


def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")
    cfg = Config()

    # ── Core config ──────────────────────────────────────
    app.secret_key                    = cfg.SECRET_KEY
    app.debug                         = cfg.DEBUG
    app.config["SESSION_COOKIE_HTTPONLY"] = cfg.SESSION_COOKIE_HTTPONLY
    app.config["SESSION_COOKIE_SAMESITE"] = cfg.SESSION_COOKIE_SAMESITE

    # ── Flask-Login ──────────────────────────────────────
    login_manager.init_app(app)
    login_manager.login_view         = cfg.LOGIN_VIEW          # redirect target
    login_manager.login_message      = "Please log in to access your dashboard."
    login_manager.login_message_category = "info"

    # user_loader — imports here to avoid circular imports
    from app.models import load_user  # noqa: F401 (registers the callback)

    # ── Blueprints ───────────────────────────────────────
    from app.auth   import bp as auth_bp
    from app.routes import bp as main_bp
    from app.data   import bp as data_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(data_bp)

    return app
