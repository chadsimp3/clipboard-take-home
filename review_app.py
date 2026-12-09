"""Local review app: list proposals with evidence; Approve / Reject / Escalate each one.

Run:  .venv/bin/python review_app.py   then open http://127.0.0.1:5000
Approve only writes to the CRM when ENABLE_WRITES=1. Otherwise it refuses and records nothing.
"""
import json

from flask import Flask, redirect, render_template_string, request

import decisions
from apply import apply_proposal
from common import CRM, ROOT, load_config, writes_enabled

app = Flask(__name__)

PAGE = """
<!doctype html><title>Bellhaven review queue</title>
<style>body{font-family:sans-serif;max-width:1100px;margin:auto}
.p{border:1px solid #ccc;padding:10px;margin:10px 0}.r5{border-left:6px solid #c33}
.r4{border-left:6px solid #e80}.r3{border-left:6px solid #db0}.r2,.r1{border-left:6px solid #3a3}
table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:3px 6px;font-size:13px}
.flag{color:#a40}pre{background:#f6f6f6;padding:6px;font-size:12px}</style>
<h2>Bellhaven review queue ({{ props|length }} open)</h2>
<p>Writes: <b>{{ 'ON' if writes else 'OFF (set ENABLE_WRITES=1 to allow Approve)' }}</b></p>
{% if msg %}<p><b>{{ msg }}</b></p>{% endif %}
{% for p in props %}
<div class="p r{{ p.risk }}">
 <b>{{ p.title }}</b> &middot; class {{ p.class }} &middot; risk {{ p.risk }}/5 &middot; id {{ p.proposal_id }}
 <p>Rule: {{ p.rule }}</p>
 {% for f in p.flags %}<div class="flag">&#9873; {{ f }}</div>{% endfor %}
 <table><tr><th>field</th><th>before</th><th>after</th></tr>
 {% for c in p.changes %}<tr><td>{{ c.field }}</td><td>{{ c.before }}</td><td>{{ c.after }}</td></tr>{% endfor %}</table>
 <details><summary>Evidence (website vs CRM) and exact API calls</summary>
 <pre>{{ p.evidence | tojson(indent=2) }}</pre><pre>{{ p.api_calls | tojson(indent=2) }}</pre></details>
 <form method="post" action="/decide">
  <input type="hidden" name="pid" value="{{ p.proposal_id }}">
  <button name="d" value="approve">Approve</button>
  <button name="d" value="reject">Reject</button>
  <button name="d" value="escalate">Escalate</button>
 </form>
</div>
{% endfor %}
"""


def open_proposals():
    """Proposals from out/proposals.json that have no decision yet."""
    report = json.loads((ROOT / "out" / "proposals.json").read_text())
    done = decisions.decided_ids(decisions.connect())
    return [p for p in report["proposals"] if p["proposal_id"] not in done]


@app.get("/")
def index():
    """Show the open review queue."""
    return render_template_string(PAGE, props=open_proposals(), writes=writes_enabled(),
                                  msg=request.args.get("msg"))


@app.post("/decide")
def decide():
    """Record a decision; on Approve (writes enabled) apply it and verify by read-back."""
    pid, choice = request.form["pid"], request.form["d"]
    prop = next(p for p in open_proposals() if p["proposal_id"] == pid)
    db = decisions.connect()
    if choice != "approve":
        decisions.record(db, pid, choice)
        return redirect(f"/?msg={choice}d {prop['title']}")
    if not writes_enabled():
        return redirect("/?msg=Writes are OFF. Nothing was written or recorded.")
    checks = apply_proposal(CRM(load_config()), prop)
    ok = all(c["ok"] for c in checks)
    decisions.record(db, pid, "approve" if ok else "approve_MISMATCH", result=json.dumps(checks))
    return redirect(f"/?msg={'Verified' if ok else 'READ-BACK MISMATCH'}: {prop['title']}")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
