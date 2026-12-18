from flask import Blueprint, abort, render_template

from .dates import next_service
from .db import get_db

bp = Blueprint("passport", __name__)


@bp.get("/p/<token>")
def show(token):
    item = get_db().execute(
        "SELECT * FROM installations WHERE token = ?", (token,)
    ).fetchone()
    if item is None:
        abort(404)
    due = next_service(item["installed_on"], item["interval_months"])
    return render_template("passport.html", item=item, due=due)
