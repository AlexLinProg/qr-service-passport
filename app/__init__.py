import os
import re

from flask import Flask

from . import db, passport
from .brigade import load_brigade


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=os.path.join(app.instance_path, "passport.db"),
        BRIGADE_CONFIG=os.environ.get("BRIGADE_CONFIG"),
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    app.config["BRIGADE"] = load_brigade(app.config["BRIGADE_CONFIG"])

    @app.context_processor
    def inject_brigade():
        return {"brigade": app.config["BRIGADE"]}

    @app.template_filter("tel")
    def tel_filter(phone):
        return re.sub(r"[\s()\-]", "", phone or "")

    db.init_app(app)
    app.register_blueprint(passport.bp)

    @app.get("/")
    def index():
        return "Сервисный паспорт работает"

    return app
