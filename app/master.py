import functools
import hmac

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)

from .db import get_db

bp = Blueprint("master", __name__, url_prefix="/master")


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("master"):
            return redirect(url_for("master.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@bp.route("/login", methods=["GET", "POST"])
def login():
    password = current_app.config.get("MASTER_PASSWORD")
    if request.method == "POST":
        given = request.form.get("password", "")
        if password and hmac.compare_digest(given.encode(), password.encode()):
            session.clear()
            session["master"] = True
            next_url = request.args.get("next", "")
            # только свои пути, чтобы не увели на чужой сайт
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("master.index")
            return redirect(next_url)
        flash("Неверный пароль")
    return render_template("master/login.html", configured=bool(password))


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("master.login"))


@bp.get("/")
@login_required
def index():
    count = get_db().execute("SELECT COUNT(*) FROM installations").fetchone()[0]
    return render_template("master/index.html", count=count)
