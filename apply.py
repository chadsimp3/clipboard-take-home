"""Apply one approved proposal through the API, then read each change back to verify it.

Order of work, so a bad write can't happen quietly:
1. Check every call: only POST/PATCH, only valid statuses (nothing is sent if one fails).
2. Stale-data check: GET every account the proposal will PATCH and compare it with the values
   the proposal was built from. If anyone changed it since the pull, stop before writing.
3. Rollback payload: the pre-write values of exactly the fields each call writes, plus the record
   id, are handed to save_rollback (the review app stores it on the decision row) BEFORE any write.
4. Run the calls in order; after each one GET the account and compare every written field.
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
    """GET each PATCH target and compare with the values the proposal expects. Raise if stale.

    Returns {path: account as read now}, so the rollback payload can reuse these GETs.
    """
    current = {}
    for pre in prop.get("preconditions", []):
        now = read(crm, pre["path"])
        current[pre["path"]] = now
        moved = {f: {"expected": want, "now": now.get(f)}
                 for f, want in pre["fields"].items() if not same(now.get(f), want)}
        if moved:
            raise StaleDataError(f"{pre['path']} changed since the pull: {moved}. Re-run the pipeline.")
    return current


def account_id(path):
    """'/accounts/<id>' -> '<id>'."""
    return path.rsplit("/", 1)[1]


def inactive_undo(record_id):
    """Ready-to-run undo for a create: PATCH status to Inactive. The API has no delete, so this is
    the only undo there is. It is stored in the rollback and NEVER run automatically."""
    if not record_id:
        return None
    return {"method": "PATCH", "path": f"/accounts/{record_id}", "body": {"status": "Inactive"},
            "record_id": record_id, "note": "Undo of a create: mark Inactive (no delete in the API). Run by hand only."}


def rollback_payload(crm, prop, current=None):
    """Pre-write values of exactly the fields this proposal writes, plus each record id.

    One entry per api_call, in call order:
      PATCH  {"call": i, "method": "PATCH", "record_id": id, "path": path,
              "existed_before": True, "before": {field: value now}}
      POST   {"call": i, "method": "POST", "record_id": None, "path": "/accounts",
              "existed_before": False, "before": None, "undo": None}
             (a created record has no before-state and no id yet; apply_proposal fills record_id
             and "undo" in after the POST returns. The API has no delete, so "undo" is a ready-to-run
             PATCH {"status": "Inactive"} on the new record (inactive_undo); it is stored, never run.)
    Only GETs are made here (usually none extra: the stale-data check already read the targets).
    """
    current = dict(current or {})
    payload = []
    for i, call in enumerate(prop["api_calls"]):
        if call["method"] == "POST":
            payload.append({"call": i, "method": "POST", "record_id": None, "path": call["path"],
                            "existed_before": False, "before": None, "undo": None})
            continue
        if call["path"] not in current:
            current[call["path"]] = read(crm, call["path"])
        now = current[call["path"]]
        payload.append({"call": i, "method": "PATCH", "record_id": account_id(call["path"]),
                        "path": call["path"], "existed_before": True,
                        "before": {f: now.get(f) for f in call["body"]}})
    return payload


def apply_proposal(crm, prop, save_rollback=None):
    """Run the proposal's api_calls in order; return a list of read-back check results.

    crm must offer write(method, path, body) and get(path). The real CRM client refuses
    to write unless ENABLE_WRITES=1, so this cannot fire by accident.
    save_rollback, if given, is called with the rollback payload AFTER the stale-data check and
    BEFORE the first write (and again after a POST, to record the new record id).
    """
    for call in prop["api_calls"]:
        check_write(call["method"], call["body"])
    current = check_preconditions(crm, prop)
    rollback = rollback_payload(crm, prop, current) if save_rollback else None
    if save_rollback:
        save_rollback(rollback)                     # stored before anything is written
    new_id, checks = None, []
    for i, call in enumerate(prop["api_calls"]):
        body = {k: (new_id if v == CREATE_ID else v) for k, v in call["body"].items()}
        resp = crm.write(call["method"], call["path"], body)
        target = call["path"]
        if call["method"] == "POST":
            new_id = new_id_from(resp)
            if not new_id:
                raise RuntimeError(f"POST returned no account id: {resp}")
            target = f"/accounts/{new_id}"
            if save_rollback:
                rollback[i]["record_id"] = new_id
                rollback[i]["undo"] = inactive_undo(new_id)
                save_rollback(rollback)
        saved = read(crm, target)
        for field, want in body.items():
            checks.append({"path": target, "field": field, "want": want,
                           "got": saved.get(field), "ok": same(saved.get(field), want)})
    return checks

