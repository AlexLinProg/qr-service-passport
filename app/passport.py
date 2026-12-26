from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, url_for)

from .dates import next_service
from .db import ITEMS_SQL, get_db

bp = Blueprint("passport", __name__)

MAX_OPEN_REQUESTS = 3


def find(token):
    item = get_db().execute(ITEMS_SQL + " WHERE i.token = ?", (token,)).fetchone()
    if item is None:
        abort(404)
    return item


@bp.get("/p/<token>")
def show(token):
    item = find(token)
    kinds = current_app.config["BRIGADE"].get("kinds", {})
    kind = kinds.get(item["kind"], {"title": item["kind"]})
    due = next_service(item["installed_on"], item["interval_months"], item["last_service_on"])
    services = get_db().execute(
        "SELECT done_on, work FROM services WHERE installation_id = ? ORDER BY done_on DESC LIMIT 5",
        (item["id"],),
    ).fetchall()
    return render_template("passport.html", item=item, kind=kind, due=due, services=services)


@bp.post("/p/<token>/request")
def make_request(token):
    item = find(token)
    # скрытое поле, люди его не видят, а боты заполняют
    if request.form.get("website"):
        return redirect(url_for("passport.show", token=token))
    contact = request.form.get("contact", "").strip()[:100]
    if not contact:
        flash("Оставьте телефон или ник, чтобы мастер мог ответить")
        return redirect(url_for("passport.show", token=token) + "#request")
    db = get_db()
    # чтобы с одной наклейки не заспамили заявками
    open_count = db.execute(
        "SELECT COUNT(*) FROM requests WHERE installation_id = ? AND closed = 0", (item["id"],)
    ).fetchone()[0]
    if open_count >= MAX_OPEN_REQUESTS:
        flash("Заявка уже есть, мастер скоро свяжется")
        return redirect(url_for("passport.show", token=token))
    db.execute(
        "INSERT INTO requests (installation_id, name, contact, message) VALUES (?, ?, ?, ?)",
        (item["id"], request.form.get("name", "").strip()[:100], contact,
         request.form.get("message", "").strip()[:1000]),
    )
    db.commit()
    flash("Заявка отправлена, мастер свяжется с вами")
    return redirect(url_for("passport.show", token=token))
