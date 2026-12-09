"""Tiny synthetic CRM + website rows for offline tests (no network, no real data needed)."""
PARENT = "001PARENTBELLHAVEN"
OTHER = "001PARENTOTHEROWNR"


def account(aid, name, street, city="Kettering", state="OH", zip_code="45429", parent=PARENT,
            parent_name="Bellhaven Senior Living (Parent Account)", status="Active",
            revenue=0, ar=0, care="Skilled Nursing", note="", chow="", dup="", phone=""):
    """One CRM account row with every field match.py reads."""
    return {"account_id": aid, "name": name, "parent_id": parent, "parent_name": parent_name,
            "billing_street": street, "billing_city": city, "billing_state": state,
            "billing_zip": zip_code, "care_type": care, "status": status, "phone": phone,
            "lifetime_revenue": revenue, "outstanding_ar": ar, "chow_current_account": chow,
            "duplicate_of_account": dup, "note": note}


def parents():
    """The Bellhaven parent and one other owner."""
    return [account(PARENT, "Bellhaven Senior Living (Parent Account)", "", city="", state="",
                    zip_code="", parent="", parent_name=""),
            account(OTHER, "Other Owner (Parent Account)", "", city="", state="", zip_code="",
                    parent="", parent_name="")]


def location(name, street, city="Kettering", state="OH", zip_code="45429",
             offers=("Short-Term Rehabilitation & Nursing",), admin="", slug=None):
    """One scraped website location."""
    return {"name": name, "street": street, "city": city, "state": state, "zip": zip_code,
            "care_offerings": list(offers), "administrator": admin, "phone": "",
            "url": f"https://example.test/communities/{slug or name.lower().replace(' ', '-')}",
            "found_on": ["/communities"]}


def write_data(folder, locations, accounts, contacts=()):
    """Write website_locations.json and crm_latest.json into folder (what match.build reads)."""
    import json
    from pathlib import Path
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "website_locations.json").write_text(json.dumps({"count": len(locations), "locations": locations}))
    (folder / "crm_latest.json").write_text(json.dumps({"accounts": accounts, "contacts": list(contacts)}))
