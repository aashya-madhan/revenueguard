from flask import Flask
from app.config import Config


def create_app():
    app = Flask(__name__, template_folder="templates", static_folder="static")
    cfg = Config()
    app.secret_key = cfg.SECRET_KEY
    app.debug = cfg.DEBUG

    from app.routes import bp
    app.register_blueprint(bp)

    return app
