"""Apply one approved proposal through the API, then read each change back to verify it."""
from match import CREATE_ID


def new_id_from(response):
    """Pull the new account id out of a POST response (bare object or wrapped in 'data')."""
    body = response.get("data", response) if isinstance(response, dict) else {}
    return body.get("account_id") or body.get("id")


def apply_proposal(crm, prop):
    """Run the proposal's api_calls in order; return a list of read-back check results.

    crm must offer write(method, path, body) and get(path). The real CRM client refuses
    to write unless ENABLE_WRITES=1, so this cannot fire by accident.
    """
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
        saved = crm.get(target)
        saved = saved.get("data", saved)
        for field, want in body.items():
            checks.append({"path": target, "field": field, "want": want,
                           "got": saved.get(field), "ok": saved.get(field) == want})
    return checks
