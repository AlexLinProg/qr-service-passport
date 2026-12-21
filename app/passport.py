from flask import Blueprint, abort, current_app, render_template

from .dates import next_service
from .db import ITEMS_SQL, get_db

bp = Blueprint("passport", __name__)


@bp.get("/p/<token>")
def show(token):
    item = get_db().execute(
        ITEMS_SQL + " WHERE i.token = ?", (token,)
    ).fetchone()
    if item is None:
        abort(404)
    kinds = current_app.config["BRIGADE"].get("kinds", {})
    kind = kinds.get(item["kind"], {"title": item["kind"]})
    due = next_service(item["installed_on"], item["interval_months"], item["last_service_on"])
    return render_template("passport.html", item=item, kind=kind, due=due)
