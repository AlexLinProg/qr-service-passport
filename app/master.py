import functools
import hmac
import secrets
from datetime import date

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)

from .dates import next_service, status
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
    brigade = current_app.config["BRIGADE"]
    kinds = brigade.get("kinds", {})
    soon_days = brigade.get("soon_days", 30)
    show = request.args.get("show", "due")
    rows = get_db().execute("SELECT * FROM installations").fetchall()
    items = []
    for row in rows:
        item = dict(row)
        item["due"] = next_service(row["installed_on"], row["interval_months"])
        item["kind_title"] = kinds.get(row["kind"], {}).get("title", row["kind"])
        item["status"] = status(item["due"], soon_days=soon_days)
        items.append(item)
    items.sort(key=lambda i: i["due"])
    counts = {
        "overdue": sum(i["status"] == "overdue" for i in items),
        "soon": sum(i["status"] == "soon" for i in items),
        "all": len(items),
    }
    if show == "due":
        items = [i for i in items if i["status"] != "ok"]
    return render_template("master/index.html", items=items, counts=counts,
                           show=show, soon_days=soon_days)


FIELDS = ("kind", "model", "serial", "installed_on", "interval_months",
          "client_name", "client_phone", "address", "note")


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    kinds = current_app.config["BRIGADE"].get("kinds", {})
    if request.method == "POST":
        data = {f: request.form.get(f, "").strip() for f in FIELDS}
        if not data["interval_months"]:
            data["interval_months"] = kinds.get(data["kind"], {}).get("interval_months", 12)
        db = get_db()
        db.execute(
            "INSERT INTO installations (token, kind, model, serial, installed_on, interval_months,"
            " client_name, client_phone, address, note)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (secrets.token_urlsafe(9), *(data[f] for f in FIELDS)),
        )
        db.commit()
        flash("Установка добавлена")
        return redirect(url_for("master.index", show="all"))
    item = {f: "" for f in FIELDS}
    item["installed_on"] = date.today().isoformat()
    return render_template("master/form.html", item=item, kinds=kinds, title="Новая установка")
