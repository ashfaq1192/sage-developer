import json
import os
import requests

TOKEN_URL = "https://oauth.accounting.sage.com/token"
BASE_URL = "https://api.accounting.sage.com/v3.1"
BUSINESS_ID = "c22cc2f79bda4b72a9cb14cd0c65d917"


def load_env_file(path=".env", override=False):
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if override or k not in os.environ:
                os.environ[k] = v


def update_env_tokens(access_token, refresh_token, path=".env"):
    lines = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()

    updates = {
        "SAGE_ACCESS_TOKEN": access_token,
        "SAGE_REFRESH_TOKEN": refresh_token,
    }
    seen = set()
    out = []
    for line in lines:
        if "=" in line and not line.lstrip().startswith("#"):
            key = line.split("=", 1)[0].strip()
            if key in updates:
                out.append(f"{key}={updates[key]}")
                seen.add(key)
                continue
        out.append(line)
    for key, val in updates.items():
        if key not in seen:
            out.append(f"{key}={val}")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def refresh_tokens():
    resp = requests.post(
        TOKEN_URL,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        data={
            "client_id": os.environ["SAGE_CLIENT_ID"].strip(),
            "client_secret": os.environ["SAGE_CLIENT_SECRET"].strip(),
            "grant_type": "refresh_token",
            "refresh_token": os.environ["SAGE_REFRESH_TOKEN"].strip(),
        },
        timeout=30,
    )
    if not resp.ok:
        print("Refresh failed:", resp.status_code, resp.text)
        resp.raise_for_status()
    data = resp.json()
    access = data["access_token"]
    refresh = data["refresh_token"]
    os.environ["SAGE_ACCESS_TOKEN"] = access
    os.environ["SAGE_REFRESH_TOKEN"] = refresh
    update_env_tokens(access, refresh)
    return access


def sage_get(path, params=None):
    access = os.environ.get("SAGE_ACCESS_TOKEN", "").strip()
    headers = {
        "Authorization": f"Bearer {access}",
        "X-Business": BUSINESS_ID,
        "Accept": "application/json",
    }
    resp = requests.get(f"{BASE_URL}{path}", headers=headers, params=params, timeout=30)
    if resp.status_code == 401:
        access = refresh_tokens()
        headers["Authorization"] = f"Bearer {access}"
        resp = requests.get(f"{BASE_URL}{path}", headers=headers, params=params, timeout=30)
    return resp


def sage_request(method, path, **kwargs):
    access = os.environ.get("SAGE_ACCESS_TOKEN", "").strip()
    headers = dict(kwargs.pop("headers", {}))
    headers.setdefault("Authorization", f"Bearer {access}")
    headers.setdefault("X-Business", BUSINESS_ID)
    headers.setdefault("Accept", "application/json")

    url = f"{BASE_URL}{path}"
    resp = requests.request(method.upper(), url, headers=headers, timeout=30, **kwargs)
    if resp.status_code == 401:
        new_access = refresh_tokens()
        headers["Authorization"] = f"Bearer {new_access}"
        resp = requests.request(method.upper(), url, headers=headers, timeout=30, **kwargs)
    return resp


if __name__ == "__main__":
    load_env_file()
    biz_resp = sage_get(f"/businesses/{BUSINESS_ID}")
    print("Business status:", biz_resp.status_code)
    print(json.dumps(biz_resp.json(), indent=2)[:2500])

    for resource in ["/contacts", "/sales_invoices", "/ledger_accounts"]:
        r = sage_get(resource, params={"items_per_page": 5})
        print(f"{resource}: {r.status_code}", "total:", r.json().get("$total") if r.ok else r.text[:200])