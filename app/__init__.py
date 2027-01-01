import hmac
import secrets
from collections import OrderedDict
from threading import Lock
from time import monotonic

from flask import Flask, abort, request, session
from flask_login import LoginManager
from psycopg2 import Error

from app.config import Config

login_manager = LoginManager()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(Config.web_settings() if test_config is None else test_config)

    def csrf_token():
        if "_csrf_token" not in session:
            session["_csrf_token"] = secrets.token_urlsafe(32)
        return session["_csrf_token"]

    app.jinja_env.globals["csrf_token"] = csrf_token
    auth_attempts = OrderedDict()
    auth_lock = Lock()
    auth_limits = {"auth.login_post": 12, "auth.signup_post": 6}

    @app.before_request
    def verify_csrf():
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            expected = session.get("_csrf_token")
            supplied = request.form.get("_csrf_token", "")
            if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
                abort(400, "The form expired. Reload the page and try again.")
        limit = auth_limits.get(request.endpoint)
        if limit:
            now = monotonic()
            key = (request.endpoint, request.remote_addr, request.form.get("email", "").strip().lower()[:200])
            with auth_lock:
                while auth_attempts and next(iter(auth_attempts.values()))[0] <= now:
                    auth_attempts.popitem(last=False)
                if key not in auth_attempts and len(auth_attempts) >= 4096:
                    abort(429, "Too many authentication attempts. Try again shortly.")
                deadline, count = auth_attempts.get(key, (now + 60, 0))
                if count >= limit:
                    abort(429, "Too many authentication attempts. Try again shortly.")
                auth_attempts[key] = (deadline, count + 1)

    @app.errorhandler(Error)
    def database_error(error):
        app.logger.error("Database operation failed (%s)", error.pgcode or type(error).__name__)
        return "The database operation could not be completed.", 503

    @app.get("/readyz")
    def readiness():
        from app.db import probe_database

        try:
            probe_database()
        except Error:
            return "Service unavailable", 503, {"Cache-Control": "no-store"}
        return "OK", 200, {"Cache-Control": "no-store"}

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"

    from app import models  # Registers the user loader.
    from app.auth import bp as auth_bp
    from app.routes import bp as main_bp
    from app.data import bp as data_bp

    for blueprint in (auth_bp, main_bp, data_bp):
        app.register_blueprint(blueprint)

    return app
