# Sage Developer

A complete Python reference workspace for Sage Business Cloud Accounting API v3.1,
OAuth 2.0, token rotation, read/write API operations, UK bookkeeping exercises,
and optional AI-assisted practice.

Use this project as a local reference for client implementations. Keep credentials
and live business data private. The end-to-end lab is intended for practice/demo
businesses, not a production accounting database.

## 1. Prerequisites

- Python 3
- Sage Business Cloud Accounting
- A company in a supported region
- A Sage Developer app
- PowerShell or another Python terminal

Install the Python package:

```powershell
py -m pip install requests
```

For the optional AI assistant, install no additional package for the Anthropic
API itself. Add `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` to `.env`.

## 2. Sage accounts and app registration

Sage uses two separate identities:

1. **Developer account** - registers the application and provides the Client ID
   and Client Secret.
2. **Sage Accounting user** - signs in during browser authorization and grants
   the app access to a business.

In Sage Developer Self Service:

1. Create an app.
2. Set the callback URL exactly to:

   ```text
   http://localhost:8000/callback
   ```

3. Save the Client ID and Client Secret securely.

Authorization codes are single-use and expire quickly. Never commit, log, or
paste authorization codes, access tokens, refresh tokens, or client secrets.

## 3. Environment configuration

Create `.env` in the project root:

```env
SAGE_CLIENT_ID=your_client_id
SAGE_CLIENT_SECRET=your_client_secret
SAGE_REDIRECT_URI=http://localhost:8000/callback
SAGE_ACCESS_TOKEN=
SAGE_REFRESH_TOKEN=
SAGE_BUSINESS_ID=your_practice_business_id

# Optional, for agent.py
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=
```

`SAGE_BUSINESS_ID` is optional for `sage_client.py`, but strongly recommended
for the lab and AI agent. `sage_core.py` uses this value when present and falls
back to the shared client business ID.

The following generated or sensitive paths must not be committed:

- `.env`
- `lab_state.json`
- `ledger_map.json`
- `exports/`
- `__pycache__/`
- `*.pyc`

They are ignored by `.gitignore`.

## 4. OAuth authorization

### Start the callback listener

```powershell
py auth_server.py
```

The listener receives Sage callbacks on `http://localhost:8000/callback`.
Leave it running while authorizing.

### Authorize in a private browser

Open this URL, replacing `YOUR_CLIENT_ID`:

```text
https://www.sageone.com/oauth2/auth/central?filter=apiv3.1&response_type=code&client_id=YOUR_CLIENT_ID&redirect_uri=http://localhost:8000/callback&scope=full_access&state=random_string
```

Sign in with the Sage Accounting user, not the Developer Portal account.
Approve access and copy only the `code` parameter from the callback URL.

Stop the callback listener after the callback is received.

### Exchange the authorization code

Exchange the code immediately:

```powershell
py exchange_tokens.py
```

Enter the authorization code at the prompt. The script:

- Loads `.env`
- Exchanges the code using `grant_type=authorization_code`
- Saves both the access token and refresh token
- Does not print the returned secrets

Afterward, verify API access:

```powershell
py sage_client.py
```

## 5. Shared API client

Use `sage_client.py` as the base module for future Sage projects.

It provides:

- `.env` loading with BOM-safe UTF-8 handling
- Bearer authentication
- `X-Business` headers
- Automatic token refresh after HTTP 401
- Refresh-token rotation persistence
- Shared GET and write helpers

```python
from sage_client import load_env_file, sage_get, sage_request

load_env_file()

contacts = sage_get("/contacts", params={"items_per_page": 20})

created = sage_request(
    "POST",
    "/contacts",
    json={
        "contact": {
            "name": "Example Customer",
            "contact_type_ids": ["CUSTOMER"],
        }
    },
)
```

Use `load_env_file()` for normal local runs. Existing process variables take
precedence. Use `load_env_file(override=True)` only when `.env` must deliberately
replace process variables.

### Pagination

```python
from sage_client import load_env_file, sage_get

load_env_file()
page = 1
items = []

while True:
    response = sage_get(
        "/contacts",
        params={"items_per_page": 100, "page": page},
    )
    response.raise_for_status()
    payload = response.json()
    items.extend(payload.get("$items", []))

    if not payload.get("$next"):
        break

    page += 1
```

## 6. End-to-end UK bookkeeping lab

The lab creates a controlled month of Sage Accounting transactions and is split
into ordered steps.

### Shared lab support

`sage_core.py` provides:

- Shared Sage authentication and HTTP requests
- Pagination
- Automatic 401 retry
- Business confirmation
- Per-business lab state
- Duplicate-protection keys
- Atomic writes for `lab_state.json` and `ledger_map.json`
- Clear API rejection messages

`lab.py` contains the read-only, dry-run, and posting scenarios.

### Safety model

Every lab step is dry-run by default:

```powershell
py lab.py <step>
```

It prints proposed Sage POST payloads without creating records.

To write, add `--post`:

```powershell
py lab.py <step> --post
```

The script then asks for the exact business name and business ID. You must type
`yes` before live writes begin.

Only use `--post` against a practice/demo business and run steps in order.

### Read-only steps

| Step | Purpose |
| --- | --- |
| `check` | Display business and core record counts |
| `businesses` | List accessible businesses |
| `map` | Match and save ledger accounts in `ledger_map.json` |
| `report` | Build a ledger-entry trial report |
| `verify` | Compare the practice scenario against expected balances |
| `export` | Export selected records into `exports/*.json` |

Run read-only discovery first:

```powershell
py lab.py check
py lab.py businesses
py lab.py map
```

Inspect `ledger_map.json` before continuing. Missing accounts are marked as
missing and may be created by the `accounts` step.

### Ordered write steps

| Step | Creates |
| --- | --- |
| `accounts` | Missing lab ledger accounts |
| `banks` | Savings and petty-cash accounts |
| `contacts` | Customer and supplier contacts |
| `items` | Stock items, a service, and an opening stock movement |
| `opening` | Opening contact, bank, and ledger balances |
| `purchases` | Purchases, electricity expense, and supplier documents |
| `sales` | Quotes, sales invoices, and a quick entry |
| `credits` | Sales and purchase credit notes |
| `money` | Receipts, refunds, and supplier payments |
| `banking` | Other receipts/payments and bank transfers |
| `void` | A test invoice and void operation |
| `adjust` | Stock damage, bad debt, journals, accrual, prepayment, and stock adjustments |

Typical dry-run sequence:

```powershell
py lab.py accounts
py lab.py banks
py lab.py contacts
py lab.py items
py lab.py opening
py lab.py purchases
py lab.py sales
py lab.py credits
py lab.py money
py lab.py banking
py lab.py void
py lab.py adjust
```

After reviewing each dry run, run the same step with `--post`:

```powershell
py lab.py accounts --post
```

Do not repeat completed steps until reviewing `lab_state.json`. The lab stores
created record IDs per business and skips keys it already recognizes.

### Report and verify

After the posting scenario is complete:

```powershell
py lab.py report
py lab.py verify
py lab.py export
```

`report` shows the account balances. `verify` compares key balances and stock
quantities against the scenario's expected outcome.

`export` writes:

- `exports/contacts.json`
- `exports/sales_invoices.json`
- `exports/purchase_invoices.json`
- `exports/contact_payments.json`
- `exports/ledger_entries.json`

## 7. Optional AI assistant

`agent.py` provides a terminal chat interface to Sage.

Add credentials to `.env`:

```env
ANTHROPIC_API_KEY=your_api_key
ANTHROPIC_MODEL=your_available_model_id
```

Run:

```powershell
py agent.py
```

The assistant can:

- Read Sage records using `sage_get`
- Suggest Sage write payloads using `sage_post`
- Print every proposed POST before sending
- Explain debit and credit effects

Before a write, it requires:

1. The exact practice business confirmation
2. An explicit `yes`
3. A final `y` to send the proposed payload

Exit with `exit` or `quit`.

The assistant sends user prompts and returned Sage record content to the
Anthropic API. Use practice data only and never place live customer or
confidential accounting data in prompts.

## 8. Token lifecycle and recovery

Sage access tokens expire approximately every five minutes. The shared client
refreshes them after a 401 response.

Refresh tokens rotate on every refresh. Every successful refresh must persist
the new access and refresh token values to `.env`.

For a new authorization grant:

1. Clear stale shell variables if needed.
2. Start `auth_server.py`.
3. Complete a private-browser authorization.
4. Exchange the new code with `exchange_tokens.py`.
5. Run `sage_client.py` or `lab.py check`.

```powershell
Remove-Item Env:SAGE_ACCESS_TOKEN, Env:SAGE_REFRESH_TOKEN, Env:SAGE_CLIENT_ID, Env:SAGE_CLIENT_SECRET -ErrorAction SilentlyContinue
```

Do not reuse an old refresh token after it has rotated. If Sage returns
`invalid_grant`, complete the browser authorization flow again.

## 9. Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| `SAGE_CLIENT_ID` missing | `.env` BOM or stale process variables | Update the loader or clear stale shell variables |
| Authorization code blank | Callback opened directly or only favicon requested | Start `auth_server.py` and open the full Sage authorization URL |
| HTTP 400 during exchange | Code expired, used, or redirect URI mismatch | Obtain a fresh code and exchange immediately |
| HTTP 401 | Access token expired | Use `sage_client.py`, `sage_core.py`, or `sage_request()` to refresh |
| HTTP 400 `invalid_grant` | Refresh token reused, expired, or revoked | Reauthorize with a new browser grant |
| JSON list returned by Sage | Error payload has an array shape | Check `resp.ok` and print `resp.text` before parsing |
| Lab missing ledger account | Ledger map not saved or account not created | Run `py lab.py map`, inspect the map, then run `accounts --post` |
| Lab skips a step unexpectedly | Matching key exists in `lab_state.json` | Inspect state and only reset it for an intentionally new practice run |
| Agent cannot start | Anthropic credentials or model missing | Add both values to `.env` |

## 10. Future-project checklist

Before adapting this workspace for a client:

1. Use the client's Sage Developer app credentials.
2. Confirm the callback URL in the Developer Portal exactly matches.
3. Store a separate refresh token per authorized business or tenant.
4. Do not share refresh tokens between environments.
5. Confirm currency, tax scheme, year-end, chart of accounts, and bank accounts.
6. Read and map required ledger IDs before constructing payloads.
7. Run `sage_client.py` and read-only endpoints first.
8. Implement dry-run and confirmation gates for writes.
9. Persist external record IDs only after Sage returns a successful response.
10. Use HTTPS and server-side secrets in deployed applications.
11. Never expose Sage or Anthropic secrets to browser JavaScript.
12. Log status codes and safe error summaries, not secret or full payload data.
