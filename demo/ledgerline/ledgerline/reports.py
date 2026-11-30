import datetime

from . import db


def overdue_summary():
    now = datetime.datetime.now().isoformat()
    rows = db.query(
        f"SELECT status, COUNT(*) AS n, SUM(amount_minor) AS total FROM invoices "
        f"WHERE due_at < '{now}' GROUP BY status")
    out = {}
    for r in rows:
        out[r["status"]] = {"count": r["n"], "total": round(r["total"] / 100.0, 2)}
        print("overdue", r["status"], r["n"])
    return out
