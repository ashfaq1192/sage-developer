"""Shared plumbing: writes, pagination, dry run, duplicate protection."""
import json
import os
import sys
from pathlib import Path

import requests

import sage_client

HERE = Path(__file__).resolve().parent
os.chdir(HERE)  # so .env is always found
sage_client.load_env_file()
BUSINESS_ID = os.environ.get("SAGE_BUSINESS_ID", "").strip() or sage_client.BUSINESS_ID
sage_client.BUSINESS_ID = BUSINESS_ID  # sage_get() now uses the practice business

STATE_FILE = HERE / "lab_state.json"
POSTING = False  # stays False (dry run) unless --post is confirmed


def fail(resp):
    sys.exit(f"\nSage rejected {resp.request.method} {resp.request.url}\n{resp.status_code}: {resp.text[:1500]}")


def get(path, **params):
    resp = sage_client.sage_get(path, params=params or None)
    if not resp.ok:
        fail(resp)
    return resp.json()


def fetch_all(path, **params):
    items, page = [], 1
    while True:
        data = get(path, items_per_page=200, page=page, **params)
        if isinstance(data, list):
            return data
        items += data.get("$items", [])
        if not data.get("$next"):
            return items
        page += 1


def send(method, path, body=None, params=None):
    """POST / PUT / DELETE with one retry after a token refresh."""
    try:
        resp = sage_client.sage_request(method, path, json=body, params=params, timeout=60)
    except requests.RequestException as exc:
        sys.exit(f"Network error: {exc}\nCheck in Sage whether the record was created BEFORE rerunning.")
    if not resp.ok:
        fail(resp)
    return resp.json() if resp.text.strip() else {}


def load_state():
    all_state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    return all_state, all_state.setdefault(BUSINESS_ID, {})


def save_state(all_state):
    temp_file = STATE_FILE.with_suffix(".tmp")
    temp_file.write_text(json.dumps(all_state, indent=2), encoding="utf-8")
    temp_file.replace(STATE_FILE)


def save_json(path, data):
    temp_file = path.with_suffix(path.suffix + ".tmp")
    temp_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temp_file.replace(path)


def once(key, path, wrapper, payload):
    """Create a record only if this lab step has not already created it."""
    all_state, state = load_state()
    if key in state:
        print(f"  skip  {key} (already created)")
        return state[key]
    if not POSTING:
        print(f"  DRY   POST {path}  [{key}]\n        {json.dumps(payload)}")
        return {"id": f"<{key}>"}
    record = send("POST", path, {wrapper: payload})
    state[key] = {"id": record["id"]}
    if record.get("payment_on_account"):
        state[key]["on_account"] = record["payment_on_account"]["id"]
    save_state(all_state)
    print(f"  OK    {key}  {record.get('displayed_as', '')}")
    status = (record.get("status") or {}).get("id", "")
    if status == "DRAFT":
        send("POST", f"{path}/{record['id']}/release")
        print(f"        released {key}")
    return state[key]


def ref(key):
    """ID of a record created by an earlier step."""
    state = load_state()[1]
    if key in state:
        return state[key]["id"]
    if not POSTING:
        return f"<{key}>"
    sys.exit(f"'{key}' does not exist yet. Run the earlier steps first.")


def confirm_business():
    global POSTING
    name = get(f"/businesses/{BUSINESS_ID}").get("displayed_as") or BUSINESS_ID
    if input(f"Write to '{name}' ({BUSINESS_ID})? Type yes: ").strip().lower() != "yes":
        sys.exit("Cancelled. Nothing was written.")
    POSTING = True
