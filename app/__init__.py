import os
import re

from flask import Flask, render_template

from . import db, master, passport, security
from .brigade import load_brigade


def create_app(test_config=None):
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

    app.config["BRIGADE"] = load_brigade(app.config["BRIGADE_CONFIG"])

    @app.context_processor
    def inject_brigade():
        return {"brigade": app.config["BRIGADE"]}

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
