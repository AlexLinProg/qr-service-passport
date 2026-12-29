import csv
import functools
import io
import hmac
import secrets
import time
from datetime import date

from flask import (Blueprint, Response, abort, current_app, flash, redirect,
                   render_template, request, session, url_for)

from .dates import days_left_text, next_service, status
from .qr import passport_url, qr_svg
from .db import ITEMS_SQL, get_db

bp = Blueprint("master", __name__, url_prefix="/master")


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("master"):
            return redirect(url_for("master.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


# неудачные входы по ip: [сколько, когда первый]. В памяти процесса, для одной бригады хватает
FAILED = {}
MAX_TRIES = 5
LOCK_SECONDS = 600


def locked(ip):
    count, since = FAILED.get(ip, (0, 0))
    if time.monotonic() - since > LOCK_SECONDS:
        FAILED.pop(ip, None)
        return False
    return count >= MAX_TRIES


@bp.route("/login", methods=["GET", "POST"])
def login():
    password = current_app.config.get("MASTER_PASSWORD")
    if request.method == "POST":
        ip = request.remote_addr or "?"
        if locked(ip):
            flash("Слишком много попыток, подождите 10 минут")
            return render_template("master/login.html", configured=bool(password)), 429
        given = request.form.get("password", "")
        if password and hmac.compare_digest(given.encode(), password.encode()):
            FAILED.pop(ip, None)
            session.clear()
            session["master"] = True
            next_url = request.args.get("next", "")
            # только свои пути, чтобы не увели на чужой сайт
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("master.index")
            return redirect(next_url)
        FAILED.setdefault(ip, [0, time.monotonic()])[0] += 1
        flash("Неверный пароль")
    return render_template("master/login.html", configured=bool(password))


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("master.login"))


SEARCH_FIELDS = ("id", "model", "serial", "client_name", "client_phone", "address", "note")


def all_items():
    brigade = current_app.config["BRIGADE"]
    kinds = brigade.get("kinds", {})
    soon_days = brigade.get("soon_days", 30)
    items = []
    for row in get_db().execute(ITEMS_SQL).fetchall():
        item = dict(row)
        item["due"] = next_service(row["installed_on"], row["interval_months"],
                                   row["last_service_on"])
        item["kind_title"] = kinds.get(row["kind"], {}).get("title", row["kind"])
        item["status"] = status(item["due"], soon_days=soon_days)
        item["left"] = days_left_text(item["due"])
        items.append(item)
    items.sort(key=lambda i: i["due"])
    return items


@bp.get("/")
@login_required
def index():
    soon_days = current_app.config["BRIGADE"].get("soon_days", 30)
    show = request.args.get("show", "due")
    q = request.args.get("q", "").strip().lower()
    items = all_items()
    counts = {
        "overdue": sum(i["status"] == "overdue" for i in items),
        "soon": sum(i["status"] == "soon" for i in items),
        "all": len(items),
    }
    if q:
        # ищем по всем полям сразу, LOWER в sqlite не дружит с кириллицей
        show = "all"
        items = [i for i in items
                 if q in " ".join(str(i[f]) for f in SEARCH_FIELDS).lower()]
    elif show == "due":
        items = [i for i in items if i["status"] != "ok"]
    return render_template("master/index.html", items=items, counts=counts,
                           show=show, soon_days=soon_days, q=q)


FIELDS = ("kind", "model", "serial", "installed_on", "interval_months",
          "client_name", "client_phone", "address", "note", "manual_url")


def read_form(form, kinds):
    data = {f: form.get(f, "").strip() for f in FIELDS}
    errors = []
    if data["kind"] not in kinds:
        errors.append("Выберите тип техники")
    if not data["model"]:
        errors.append("Модель обязательна")
    try:
        installed = date.fromisoformat(data["installed_on"])
        if installed > date.today():
            errors.append("Дата установки в будущем")
    except ValueError:
        errors.append("Неверная дата установки")
    # только обычные ссылки, javascript: и прочее клиенту не покажем
    if data["manual_url"] and not data["manual_url"].startswith(("http://", "https://")):
        errors.append("Ссылка на инструкцию должна начинаться с http:// или https://")
    if not data["interval_months"]:
        data["interval_months"] = kinds.get(data["kind"], {}).get("interval_months", 12)
    try:
        data["interval_months"] = int(data["interval_months"])
        if not 1 <= data["interval_months"] <= 60:
            raise ValueError
    except ValueError:
        errors.append("Интервал обслуживания - число месяцев от 1 до 60")
    return data, errors


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    kinds = current_app.config["BRIGADE"].get("kinds", {})
    if request.method == "POST":
        data, errors = read_form(request.form, kinds)
        if errors:
            for e in errors:
                flash(e)
            return render_template("master/form.html", item=data, kinds=kinds,
                                   title="Новая установка"), 400
        db = get_db()
        db.execute(
            "INSERT INTO installations (token, " + ", ".join(FIELDS) + ")"
            " VALUES (?" + ", ?" * len(FIELDS) + ")",
            (secrets.token_urlsafe(9), *(data[f] for f in FIELDS)),
        )
        db.commit()
        flash("Установка добавлена")
        return redirect(url_for("master.index", show="all"))
    item = {f: "" for f in FIELDS}
    item["installed_on"] = date.today().isoformat()
    return render_template("master/form.html", item=item, kinds=kinds, title="Новая установка")


def get_item(item_id):
    row = get_db().execute(ITEMS_SQL + " WHERE i.id = ?", (item_id,)).fetchone()
    if row is None:
        abort(404)
    return row


@bp.get("/<int:item_id>")
@login_required
def item(item_id):
    row = get_item(item_id)
    brigade = current_app.config["BRIGADE"]
    kind = brigade.get("kinds", {}).get(row["kind"], {"title": row["kind"]})
    due = next_service(row["installed_on"], row["interval_months"], row["last_service_on"])
    services = get_db().execute(
        "SELECT * FROM services WHERE installation_id = ? ORDER BY done_on DESC, id DESC",
        (item_id,),
    ).fetchall()
    return render_template("master/item.html", item=row, kind=kind, due=due, services=services,
                           state=status(due, soon_days=brigade.get("soon_days", 30)),
                           today=date.today().isoformat(),
                           url=passport_url(row["token"]),
                           qr=qr_svg(passport_url(row["token"]), brigade.get("color", "#000000")))


@bp.get("/<int:item_id>/qr.svg")
@login_required
def qr_file(item_id):
    row = get_item(item_id)
    svg = qr_svg(passport_url(row["token"]))
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400" ', 1)
    return Response(svg, mimetype="image/svg+xml", headers={
        "Content-Disposition": f'attachment; filename="passport-{row["id"]:04d}.svg"'})


@bp.post("/<int:item_id>/service")
@login_required
def add_service(item_id):
    get_item(item_id)
    try:
        done_on = date.fromisoformat(request.form.get("done_on") or date.today().isoformat())
    except ValueError:
        flash("Неверная дата обслуживания")
        return redirect(url_for("master.item", item_id=item_id))
    db = get_db()
    db.execute(
        "INSERT INTO services (installation_id, done_on, work) VALUES (?, ?, ?)",
        (item_id, done_on.isoformat(), request.form.get("work", "").strip()),
    )
    db.commit()
    flash("Обслуживание записано")
    return redirect(url_for("master.item", item_id=item_id))


@bp.route("/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def edit(item_id):
    row = get_item(item_id)
    kinds = current_app.config["BRIGADE"].get("kinds", {})
    title = f"Правка № {row['id']:04d}"
    if request.method == "POST":
        data, errors = read_form(request.form, kinds)
        if errors:
            for e in errors:
                flash(e)
            return render_template("master/form.html", item=data, kinds=kinds, title=title), 400
        db = get_db()
        db.execute(
            "UPDATE installations SET " + ", ".join(f"{f} = ?" for f in FIELDS) + " WHERE id = ?",
            (*(data[f] for f in FIELDS), item_id),
        )
        db.commit()
        flash("Сохранено")
        return redirect(url_for("master.item", item_id=item_id))
    return render_template("master/form.html", item=row, kinds=kinds, title=title)


@bp.get("/stickers")
@login_required
def stickers():
    brigade = current_app.config["BRIGADE"]
    # с какого по какой номер печатать, по умолчанию все
    first = request.args.get("from", type=int) or 1
    last = request.args.get("to", type=int) or 10**9
    rows = get_db().execute(
        "SELECT id, token FROM installations WHERE id BETWEEN ? AND ? ORDER BY id", (first, last)
    ).fetchall()
    color = brigade.get("color", "#000000")
    items = [{"id": r["id"], "qr": qr_svg(passport_url(r["token"]), color)} for r in rows]
    sticker = {"width_mm": 50, "height_mm": 30, "title": "Сервисный паспорт", "hint": ""}
    sticker.update(brigade.get("sticker", {}))
    return render_template("master/stickers.html", items=items, brigade=brigade, sticker=sticker,
                           first=request.args.get("from", ""), last=request.args.get("to", ""))


@bp.app_context_processor
def open_requests():
    if not session.get("master"):
        return {}
    n = get_db().execute("SELECT COUNT(*) FROM requests WHERE closed = 0").fetchone()[0]
    return {"open_requests": n}


@bp.get("/requests")
@login_required
def requests_list():
    rows = get_db().execute(
        "SELECT r.*, i.model, i.address, i.client_name FROM requests r"
        " JOIN installations i ON i.id = r.installation_id"
        " ORDER BY r.closed, r.created_at DESC LIMIT 200"
    ).fetchall()
    return render_template("master/requests.html", rows=rows)


@bp.post("/requests/<int:request_id>/close")
@login_required
def close_request(request_id):
    db = get_db()
    db.execute("UPDATE requests SET closed = 1 WHERE id = ?", (request_id,))
    db.commit()
    return redirect(url_for("master.requests_list"))


@bp.get("/export.csv")
@login_required
def export_csv():
    # кого обзвонить: просроченные и те, кому скоро. Разделитель ; чтобы Excel открыл сразу
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(["Номер", "Срок", "Статус", "Клиент", "Телефон", "Адрес", "Техника", "Модель",
                     "Последнее обслуживание"])
    names = {"overdue": "просрочено", "soon": "скоро"}
    for i in all_items():
        if i["status"] == "ok":
            continue
        writer.writerow([f"{i['id']:04d}", i["due"].isoformat(), names[i["status"]], i["client_name"],
                         i["client_phone"], i["address"], i["kind_title"], i["model"],
                         i["last_service_on"] or ""])
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv", headers={
        "Content-Disposition": f'attachment; filename="obzvon-{date.today().isoformat()}.csv"'})


@bp.post("/<int:item_id>/delete")
@login_required
def delete(item_id):
    row = get_item(item_id)
    db = get_db()
    db.execute("DELETE FROM installations WHERE id = ?", (item_id,))
    db.commit()
    flash(f"Установка № {row['id']:04d} удалена, её наклейка больше не откроется")
    return redirect(url_for("master.index", show="all"))
