"""Apply one approved proposal through the API, then read each change back to verify it.

Order of work, so a bad write can't happen quietly:
1. Check every call: only POST/PATCH, only valid statuses (nothing is sent if one fails).
2. Stale-data check: GET every account the proposal will PATCH and compare it with the values
   the proposal was built from. If anyone changed it since the pull, stop before writing.
3. Run the calls in order; after each one GET the account and compare every written field.
"""
from common import check_write
from match import CREATE_ID


class StaleDataError(RuntimeError):
    """The CRM changed since the proposal was built; nothing was written."""


def new_id_from(response):
    """Pull the new account id out of a POST response (bare object or wrapped in 'data')."""
    body = response.get("data", response) if isinstance(response, dict) else {}
    return body.get("account_id") or body.get("id")


def same(a, b):
    """Equal, treating None and '' as the same empty value."""
    return a == b or (a in (None, "") and b in (None, ""))


def read(crm, path):
    """GET one account and unwrap {'data': ...} if the API wraps it."""
    saved = crm.get(path)
    return saved.get("data", saved) if isinstance(saved, dict) else {}


def check_preconditions(crm, prop):
    """GET each PATCH target and compare with the values the proposal expects. Raise if stale."""
    for pre in prop.get("preconditions", []):
        now = read(crm, pre["path"])
        moved = {f: {"expected": want, "now": now.get(f)}
                 for f, want in pre["fields"].items() if not same(now.get(f), want)}
        if moved:
            raise StaleDataError(f"{pre['path']} changed since the pull: {moved}. Re-run the pipeline.")


def apply_proposal(crm, prop):
    """Run the proposal's api_calls in order; return a list of read-back check results.

    crm must offer write(method, path, body) and get(path). The real CRM client refuses
    to write unless ENABLE_WRITES=1, so this cannot fire by accident.
    """
    for call in prop["api_calls"]:
        check_write(call["method"], call["body"])
    check_preconditions(crm, prop)
    new_id, checks = None, []
    for call in prop["api_calls"]:
        body = {k: (new_id if v == CREATE_ID else v) for k, v in call["body"].items()}
        resp = crm.write(call["method"], call["path"], body)
        target = call["path"]
        if call["method"] == "POST":
            new_id = new_id_from(resp)
            if not new_id:
                raise RuntimeError(f"POST returned no account id: {resp}")
            target = f"/accounts/{new_id}"
        saved = read(crm, target)
        for field, want in body.items():
            checks.append({"path": target, "field": field, "want": want,
                           "got": saved.get(field), "ok": same(saved.get(field), want)})
    return checks
