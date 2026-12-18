import os

from flask import Flask

from . import db, passport


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        DATABASE=os.path.join(app.instance_path, "passport.db"),
    )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    app.register_blueprint(passport.bp)

    @app.get("/")
    def index():
        return "Сервисный паспорт работает"

    return app
