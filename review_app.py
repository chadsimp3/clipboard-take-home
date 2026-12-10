"""Local review app: list proposals with evidence; Approve / Reject / Escalate each one.

Run:  .venv/bin/python review_app.py   then open http://127.0.0.1:5000
Approve only writes to the CRM when ENABLE_WRITES=1. Otherwise it refuses and records nothing.

Safety on Approve:
- The decision row is written as 'pending' BEFORE any CRM call. A second click, a second tab
  or a retry after a failure finds that row and gets 409, so a POST can never run twice.
- Any error is recorded as 'failed' with the message, and the item moves to "Needs attention".
- apply.py GETs each account first and stops if it changed since the pull (stale data).
- After that check and before the first write, the pre-write values of exactly the fields being
  written (plus the record id) are stored in the decision row's 'rollback' column.
- A decided id gets 409, an unknown id 404. Never a 500.
- Escalate keeps the item visible (own section), takes an optional reason (kept in the decision row
  and in state/holds.json) and puts a hold on the item. A held or escalated item, one that touches a
  held account, or one that breaks an order rule cannot be approved (409 "Refused") until the hold
  is cleared by hand (python rules.py clear <id> --by NAME). Reject is never blocked.
"""
import json

from flask import Flask, redirect, render_template_string, request

import decisions
import rules
from apply import apply_proposal
from common import CRM, ROOT, load_config, writes_enabled

app = Flask(__name__)

# Overridable for tests (they point these at a temp folder and a fake CRM).
PROPOSALS_PATH = ROOT / "out" / "proposals.json"
DB_PATH = None                      # None = config decisions_db
EXPORT_PATH = ROOT / "state" / "decisions.json"   # committed to git; the daily job restores from it
make_crm = lambda: CRM(load_config())  # noqa: E731
CHOICES = ("approve", "reject", "escalate")
ATTENTION = ("pending", "failed", "approve_MISMATCH")

PAGE = """
<!doctype html><title>Bellhaven review queue</title>
<style>body{font-family:sans-serif;max-width:1100px;margin:auto}
.p{border:1px solid #ccc;padding:10px;margin:10px 0}.r5{border-left:6px solid #c33}
.r4{border-left:6px solid #e80}.r3{border-left:6px solid #db0}.r2,.r1{border-left:6px solid #3a3}
.esc{background:#fff8e6}.bad{background:#fdecec}
table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:3px 6px;font-size:13px}
.flag{color:#a40}pre{background:#f6f6f6;padding:6px;font-size:12px}</style>
<h2>Bellhaven review queue ({{ props|length }} open, {{ escalated|length }} escalated,
 {{ attention|length }} need attention)</h2>
<p>Writes: <b>{{ 'ON' if writes else 'OFF (set ENABLE_WRITES=1 to allow Approve)' }}</b></p>
{% if msg %}<p><b>{{ msg }}</b></p>{% endif %}
{% macro card(p, extra='') %}
<div class="p r{{ p.risk }} {{ extra }}">
 <b>{{ p.title }}</b> &middot; class {{ p.class }} &middot; risk {{ p.risk }}/5 &middot; id {{ p.proposal_id }}
 <p>Rule: {{ p.rule }}</p>
 {% for f in p.flags %}<div class="flag">&#9873; {{ f }}</div>{% endfor %}
 <table><tr><th>field</th><th>before</th><th>after</th></tr>
 {% for c in p.changes %}<tr><td>{{ c.field }}</td><td>{{ c.before }}</td><td>{{ c.after }}</td></tr>{% endfor %}</table>
 <details><summary>Evidence (website vs CRM) and exact API calls</summary>
 <pre>{{ p.evidence | tojson(indent=2) }}</pre><pre>{{ p.api_calls | tojson(indent=2) }}</pre></details>
 {{ caller() if caller else '' }}
</div>
{% endmacro %}
{% macro buttons(p, allow_escalate=True) %}
 <form method="post" action="/decide">
  <input type="hidden" name="pid" value="{{ p.proposal_id }}">
  {% if allow_escalate %}<input name="reason" placeholder="escalate reason (optional)" size="40">{% endif %}
  <button name="d" value="approve">Approve</button>
  <button name="d" value="reject">Reject</button>
  {% if allow_escalate %}<button name="d" value="escalate">Escalate</button>{% endif %}
 </form>
{% endmacro %}
<h3>Open</h3>
{% for p in props %}{% call card(p) %}{{ buttons(p) }}{% endcall %}{% endfor %}
<h3>Escalated (status: escalate, waiting for a second look)</h3>
{% for r in escalated %}{% call card(r.proposal, 'esc') %}
 <p>Escalated by {{ r.reviewer }} at {{ r.decided_at }}. Reason: {{ r.result or '(none recorded; see state/holds.json)' }}
  <br>Approve is refused until the hold is cleared (python rules.py clear {{ r.proposal_id }} --by NAME).</p>{{ buttons(r.proposal, False) }}{% endcall %}
{% else %}<p>None.</p>{% endfor %}
<h3>Needs attention (pending, failed or read-back mismatch; fix by hand, never retried)</h3>
{% for r in attention %}<div class="p bad"><b>{{ r.decision }}</b> &middot; {{ r.proposal.title if r.proposal else r.proposal_id }}
 &middot; id {{ r.proposal_id }} &middot; {{ r.decided_at }}<pre>{{ r.result }}</pre></div>
{% else %}<p>None.</p>{% endfor %}
<h3>Decided</h3>
<table><tr><th>when</th><th>decision</th><th>item</th><th>id</th></tr>
{% for r in done %}<tr><td>{{ r.decided_at }}</td><td>{{ r.decision }}</td>
<td>{{ r.proposal.title if r.proposal else '' }}</td><td>{{ r.proposal_id }}</td></tr>{% endfor %}</table>
"""

NOTE = """<!doctype html><title>{{ code }}</title><p><b>{{ code }}</b> {{ text }}</p><p><a href="/">Back to the queue</a></p>"""


def db():
    """Open the decisions database (temp path in tests)."""
    return decisions.connect(DB_PATH)


def open_proposals(con=None):
    """Proposals from out/proposals.json that have no decision yet."""
    report = json.loads(PROPOSALS_PATH.read_text())
    done = decisions.decided_ids(con or db())
    return [p for p in report["proposals"] if p["proposal_id"] not in done]


@app.get("/")
def index():
    """Show the open queue, escalated items, items that need attention, and the decision log."""
    con = db()
    rows = decisions.rows(con)
    return render_template_string(
        PAGE, props=open_proposals(con), writes=writes_enabled(), msg=request.args.get("msg"),
        escalated=[r for r in rows if r["decision"] == "escalate" and r["proposal"]],
        attention=[r for r in rows if r["decision"] in ATTENTION],
        done=[r for r in rows if r["decision"] in ("approve", "reject")])


def export(con):
    """Keep state/decisions.json in step with the database after every decision."""
    decisions.export_json(con, EXPORT_PATH)


def note(code, text):
    """A small page with an HTTP status (409 already decided, 404 unknown, 400 bad input)."""
    return render_template_string(NOTE, code=code, text=text), code


@app.post("/decide")
def decide():
    """Record a decision; on Approve (writes enabled) lock, apply, verify by read-back."""
    pid, choice = request.form.get("pid", ""), request.form.get("d", "")
    if choice not in CHOICES:
        return note(400, f"Unknown decision {choice!r}.")
    con = db()
    existing = decisions.get(con, pid)
    if existing and existing["decision"] not in decisions.REOPENABLE:
        return note(409, f"Already decided: {existing['decision']} at {existing['decided_at']}. Nothing done.")
    if existing:  # escalated: proposal comes from the stored copy
        prop = json.loads(existing["proposal"]) if existing["proposal"] else None
        if choice == "escalate":
            return note(409, "Already escalated.")
    else:
        prop = next((p for p in open_proposals(con) if p["proposal_id"] == pid), None)
    if prop is None:
        return note(404, f"No open proposal with id {pid!r}. Re-run the pipeline or reload the page.")
    reason = request.form.get("reason", "").strip()[:2000]
    if choice == "approve":
        why = rules.block_reason(con, prop, pid)
        if why:
            return note(409, f"Refused. {why} Nothing was written.")

    if choice != "approve":
        if not decisions.claim(con, pid, choice, prop, result=reason if choice == "escalate" else ""):
            return note(409, "Someone decided this a moment ago. Nothing done.")
        if choice == "escalate":
            rules.add_escalation_hold(pid, prop.get("title", ""), reason, "Chad Simpson", decisions._now_ms())
        export(con)
        return redirect(f"/?msg={choice}d {prop['title']}")

    if not writes_enabled():
        return redirect("/?msg=Writes are OFF. Nothing was written or recorded.")
    try:
        locked = decisions.claim(con, pid, "pending", prop)     # the lock: before ANY CRM call
    except decisions.Refused as exc:                            # belt and braces: claim re-checks the rules
        return note(409, f"Refused. {exc} Nothing was written.")
    if not locked:
        return note(409, "This approval is already running or done. Nothing done.")
    try:
        checks = apply_proposal(make_crm(), prop,
                                save_rollback=lambda payload: decisions.set_rollback(con, pid, payload))
    except Exception as exc:  # noqa: BLE001 - every failure must be recorded, never retried blindly
        decisions.finish(con, pid, "failed", json.dumps({"error": f"{type(exc).__name__}: {exc}"}))
        export(con)
        return redirect(f"/?msg=FAILED (recorded, see Needs attention): {prop['title']}")
    ok = all(c["ok"] for c in checks)
    decisions.finish(con, pid, "approve" if ok else "approve_MISMATCH", json.dumps(checks))
    export(con)
    return redirect(f"/?msg={'Verified' if ok else 'READ-BACK MISMATCH'}: {prop['title']}")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
