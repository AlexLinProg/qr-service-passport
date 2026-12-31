import os
import re
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template

from . import db, master, passport, security
from .brigade import load_brigade
from .dates import parse


def create_app(test_config=None):
    # flask run сам читает .env, а gunicorn нет, поэтому гружу явно
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=os.path.join(app.instance_path, "passport.db"),
        BRIGADE_CONFIG=os.environ.get("BRIGADE_CONFIG"),
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev"),
        MASTER_PASSWORD=os.environ.get("MASTER_PASSWORD", ""),
        PUBLIC_URL=os.environ.get("PUBLIC_URL", ""),
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)
    if app.config["SECRET_KEY"] in ("dev", "change_me_to_long_random_string") and not app.config.get("TESTING"):
        app.logger.warning("SECRET_KEY не поменян, вход мастера можно подделать. Впишите свой в .env")

    app.config["BRIGADE"] = load_brigade(app.config["BRIGADE_CONFIG"])

    @app.context_processor
    def inject_brigade():
        return {"brigade": app.config["BRIGADE"]}

    @app.template_filter("ru_date")
    def ru_date_filter(value):
        # 2026-05-01 -> 01.05.2026, так привычнее и мастеру, и клиенту
        d = parse(value[:10] if isinstance(value, str) else value)
        return d.strftime("%d.%m.%Y") if d else ""

    @app.template_filter("tel")
    def tel_filter(phone):
        return re.sub(r"[\s()\-]", "", phone or "")

    db.init_app(app)
    security.init_app(app)
    app.register_blueprint(passport.bp)
    app.register_blueprint(master.bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.errorhandler(400)
    def bad_request(_e):
        return render_template("bad_request.html"), 400

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("not_found.html"), 404

    return app
