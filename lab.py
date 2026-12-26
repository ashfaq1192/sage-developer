"""Sage Accounting lab from the terminal.

  py lab.py <step>          dry run: shows what would be sent
  py lab.py <step> --post   writes to Sage after you type yes

Steps, in order: see STEPS at the bottom of this file, or run `py lab.py help`.
"""
import json
import sys

import sage_core as core
from sage_core import get, fetch_all, once, ref

MAP_FILE = core.HERE / "ledger_map.json"
STD, NONE = "GB_STANDARD", "GB_NO_TAX"
OB_DATE = "2026-10-31"

# key: (names to look for, name if it must be created, new nominal code, account type words)
ACCOUNTS = {
    "sales":            (["sales - products", "sales type a", "sales"], "Lab Sales", 4950, "sales"),
    "cogs":             (["cost of sales - goods", "cost of sales"], "Lab Cost of Sales", 5950, "direct"),
    "stock":            (["stock", "stocks"], "Lab Stock", 1051, "current asset"),
    "opening_stock":    (["opening stock"], "Opening Stock", 5200, "direct"),
    "closing_stock":    (["closing stock"], "Closing Stock", 5201, "direct"),
    "equipment":        (["office equipment"], "Lab Office Equipment", 51, "fixed asset"),
    "acc_depreciation": (["office equipment depreciation", "accumulated depreciation"], "Accumulated Depreciation", 52, "fixed asset"),
    "capital":          (["share capital", "ordinary shares", "capital"], "Lab Share Capital", 3010, "equity"),
    "retained":         (["retained earnings", "profit and loss account", "retained profit"], "Lab Retained Earnings", 3210, "equity"),
    "electricity":      (["electricity", "heat, light and power"], "Electricity", 7210, "overhead"),
    "rent":             (["rent"], "Rent", 7110, "overhead"),
    "stationery":       (["stationery", "printing and stationery", "office stationery"], "Stationery", 7510, "overhead"),
    "bank_charges":     (["bank charges", "bank charges and interest"], "Bank Charges", 7910, "overhead"),
    "depreciation":     (["depreciation"], "Lab Depreciation", 8010, "overhead"),
    "accountancy":      (["accountancy fees", "accountancy"], "Accountancy Fees", 7610, "overhead"),
    "bad_debts":        (["bad debts", "bad debt expense"], "Bad Debts", 8110, "overhead"),
    "accruals":         (["accruals"], "Accruals", 2110, "current liabilities"),
    "prepayments":      (["prepayments"], "Prepayments", 1105, "current asset"),
}


def ledger_accounts():
    return fetch_all("/ledger_accounts", attributes="all")


def acc(key):
    mapping = json.loads(MAP_FILE.read_text()) if MAP_FILE.exists() else {}
    if mapping.get(key):
        return mapping[key]["id"]
    if not core.POSTING:
        return f"<account:{key}>"
    sys.exit(f"No ledger account mapped for '{key}'. Run: py lab.py map, then py lab.py accounts --post")


def bank(key):
    words = {"current": ["current"], "savings": ["savings"], "petty": ["petty", "cash"]}[key]
    for word in words:
        for b in fetch_all("/bank_accounts", attributes="all"):
            if word in b.get("displayed_as", "").lower():
                return b["id"]
    if not core.POSTING:
        return f"<bank:{key}>"
    sys.exit(f"Bank account '{key}' not found. Run: py lab.py banks --post")


def type_id(path, words):
    types = fetch_all(path)
    for t in types:
        if words in t.get("displayed_as", "").lower():
            return t["id"]
    sys.exit(f"No type matching '{words}' in {path}: {[t.get('displayed_as') for t in types]}")


def line(text, account, qty, price, vat=STD, **item):
    net = round(qty * price, 2)
    tax = round(net * 0.2, 2) if vat == STD else 0
    return dict(description=text, ledger_account_id=account, quantity=qty, unit_price=price,
                net_amount=net, tax_rate_id=vat, tax_amount=tax, total_amount=round(net + tax, 2), **item)


def chairs(n, side="sales"):
    return line("Office Chair", acc("sales" if side == "sales" else "cogs"), n,
                70 if side == "sales" else 40, product_id=ref("chair"))


def lamps(n, side="sales"):
    return line("Desk Lamp", acc("sales" if side == "sales" else "cogs"), n,
                25 if side == "sales" else 15, product_id=ref("lamp"))


def assembly(n):
    return line("Assembly Service", acc("sales"), n, 50, service_id=ref("assembly"))


# ---------- read-only steps ----------
def step_check():
    b = get(f"/businesses/{core.BUSINESS_ID}")
    print("Business:", b.get("displayed_as"), core.BUSINESS_ID)
    for path in ["/contacts", "/sales_invoices", "/purchase_invoices", "/journals"]:
        print(f"  {path}: {get(path).get('$total')}")
    print("Financial settings:")
    fs = get("/financial_settings")
    for k in ["accounts_start_date", "year_end_date", "year_end_lockdown_date", "tax_scheme", "mtd_connected"]:
        print(f"  {k}: {fs.get(k)}")


def step_businesses():
    for b in fetch_all("/businesses"):
        print(b["id"], b.get("displayed_as"))


def step_map():
    found = {a.get("displayed_as", "").split(" (")[0].strip().lower(): a for a in ledger_accounts()}
    mapping = {}
    for key, (names, *_) in ACCOUNTS.items():
        hit = next((found[n] for n in names if n in found), None)
        mapping[key] = {"id": hit["id"], "name": hit["displayed_as"]} if hit else None
        print(f"  {key:18} {hit['displayed_as'] if hit else '** missing: will be created **'}")
    core.save_json(MAP_FILE, mapping)
    print("Saved ledger_map.json. Check every line before posting.")


# ---------- write steps ----------
def step_accounts():
    if not MAP_FILE.exists():
        sys.exit("Run: py lab.py map")
    mapping = json.loads(MAP_FILE.read_text())
    used = {a.get("nominal_code") for a in ledger_accounts()}
    types = fetch_all("/ledger_account_types")
    for key, (_, name, code, words) in ACCOUNTS.items():
        if mapping.get(key):
            continue
        kind = next((t for t in types if words in t.get("displayed_as", "").lower()), None)
        if not kind:
            sys.exit(f"No account type for '{words}': {[t.get('displayed_as') for t in types]}")
        while code in used:
            code += 1
        used.add(code)
        record = once(f"acc_{key}", "/ledger_accounts", "ledger_account", {
            "ledger_account_type_id": kind["id"], "included_in_chart": True, "name": name,
            "display_name": name, "nominal_code": code, "visible_in_journals": True,
            "visible_in_reporting": True, "visible_in_sales": True, "visible_in_expenses": True,
            "visible_in_other_payments": True, "visible_in_other_receipts": True})
        if core.POSTING:
            mapping[key] = {"id": record["id"], "name": name}
            core.save_json(MAP_FILE, mapping)


def step_banks():
    existing = " ".join(b.get("displayed_as", "").lower() for b in fetch_all("/bank_accounts"))
    for key, word, name, kind in [("savings", "savings", "Savings Account", "savings"),
                                  ("petty", "petty", "Petty Cash", "cash")]:
        if word in existing:
            print(f"  skip  {name} exists")
            continue
        once(f"bank_{key}", "/bank_accounts", "bank_account", {
            "bank_account_type_id": type_id("/bank_account_types", kind),
            "bank_account_details": {"account_name": name}})


def step_contacts():
    for key, name, kind in [("alpha", "Alpha Ltd", "CUSTOMER"), ("beta", "Beta Traders", "CUSTOMER"),
                            ("gamma", "Gamma Co", "CUSTOMER"), ("midland", "Midland Furniture Ltd", "VENDOR"),
                            ("bright", "Bright Lights Ltd", "VENDOR"), ("utilities", "City Utilities", "VENDOR")]:
        body = {"name": name, "contact_type_ids": [kind]}
        if key == "alpha":
            body.update(credit_limit=2000, credit_days=30)
        once(key, "/contacts", "contact", body)


def step_items():
    for key, code, name, cost in [("chair", "CHAIR", "Office Chair", 40), ("lamp", "LAMP", "Desk Lamp", 15)]:
        once(key, "/stock_items", "stock_item", {
            "item_code": code, "description": name, "cost_price": cost,
            "sales_ledger_account_id": acc("sales"), "purchase_ledger_account_id": acc("cogs")})
    once("assembly", "/services", "service", {"description": "Assembly Service", "sales_ledger_account_id": acc("sales")})
    once("open_chairs", "/stock_movements", "stock_movement", {
        "stock_item_id": ref("chair"), "date": "2026-11-01", "quantity": 20, "cost_price": 40,
        "details": "Opening quantity"})


def step_opening():
    for key, contact, kind, reference, amount in [
            ("ob_s1", "alpha", "CUSTOMER_OPENING_BALANCE_INVOICE", "OB-S1", 1200),
            ("ob_p1", "midland", "VENDOR_OPENING_BALANCE_INVOICE", "OB-P1", 600)]:
        once(key, "/contact_opening_balances", "contact_opening_balance", {
            "contact_opening_balance_type_id": kind, "date": OB_DATE, "contact_id": ref(contact),
            "reference": reference, "total_amount": amount, "net_amount": amount,
            "tax_rate_id": NONE, "tax_amount": 0})
    once("ob_bank", "/bank_opening_balances", "bank_opening_balance",
         {"bank_account_id": bank("current"), "date": OB_DATE, "debit": 10000, "credit": 0})
    for key, dr, cr in [("stock", 800, 0), ("equipment", 3000, 0), ("capital", 0, 10000), ("retained", 0, 4400)]:
        once(f"ob_{key}", "/ledger_account_opening_balances", "ledger_account_opening_balance",
             {"ledger_account_id": acc(key), "debit": dr, "credit": cr, "details": "Opening balance"})


def purchase(key, contact, date, lines):
    once(key, "/purchase_invoices", "purchase_invoice", {
        "contact_id": ref(contact), "date": date, "due_date": "2026-12-08", "reference": key.upper(),
        "vendor_reference": key.upper(), "invoice_lines": lines})


def step_purchases():
    purchase("pi1", "midland", "2026-11-02", [chairs(10, "buy")])
    purchase("pi2", "bright", "2026-11-02", [lamps(20, "buy")])
    purchase("pi3", "utilities", "2026-11-08", [line("Electricity", acc("electricity"), 1, 150)])


def invoice(key, contact, date, lines, **extra):
    once(key, "/sales_invoices", "sales_invoice", dict(
        contact_id=ref(contact), date=date, reference=key.upper(), invoice_lines=lines, **extra))


def step_sales():
    quote_lines = [chairs(10), assembly(2)]
    once("q1", "/sales_quotes", "sales_quote", {
        "contact_id": ref("beta"), "date": "2026-11-01", "expiry_date": "2026-11-30",
        "reference": "Q1", "quote_lines": quote_lines})
    invoice("inv1", "beta", "2026-11-03", quote_lines, original_quote_estimate_id=ref("q1"))
    invoice("inv2", "alpha", "2026-11-05", [lamps(8)])
    invoice("inv3", "gamma", "2026-11-10", [chairs(4)])
    once("qe1", "/sales_quick_entries", "sales_quick_entry", {
        "quick_entry_type_id": type_id("/quick_entry_types", "invoice"), "date": "2026-11-20",
        "contact_id": ref("beta"), "reference": "QE1", "ledger_account_id": acc("sales"),
        "tax_rate_id": STD, "tax_amount": 20, "total_amount": 120})


def credit(key, side, contact, date, lines):
    once(key, f"/{side}_credit_notes", f"{side}_credit_note", {
        "contact_id": ref(contact), "date": date, "reference": key.upper(), "credit_note_lines": lines})


def step_credits():
    credit("cn1", "sales", "beta", "2026-11-11", [chairs(1)])
    credit("cn2", "sales", "alpha", "2026-11-16", [lamps(2)])
    credit("scn1", "purchase", "midland", "2026-11-17", [chairs(1, "buy")])
    credit("scn2", "purchase", "bright", "2026-11-17", [lamps(2, "buy")])


def payment(key, kind, contact, date, total, allocations, **extra):
    once(key, "/contact_payments", "contact_payment", dict(
        transaction_type_id=kind, contact_id=ref(contact), bank_account_id=bank("current"),
        date=date, total_amount=total, reference=key.upper(),
        allocated_artefacts=[{"artefact_id": a, "amount": v} for a, v in allocations], **extra))


def step_money():
    payment("r_ob", "CUSTOMER_RECEIPT", "alpha", "2026-11-12", 1200, [(ref("ob_s1"), 1200)])
    payment("r_beta", "CUSTOMER_RECEIPT", "beta", "2026-11-15", 876, [(ref("inv1"), 960), (ref("cn1"), -84)])
    payment("r_alpha", "CUSTOMER_RECEIPT", "alpha", "2026-11-16", 100, [(ref("inv2"), 160), (ref("cn2"), -60)])
    payment("r_gamma", "CUSTOMER_RECEIPT", "gamma", "2026-11-17", 400, [(ref("inv3"), 336)],
            payment_on_account={"contact_id": ref("gamma"), "date": "2026-11-17", "total_amount": 64,
                                "net_amount": 64, "tax_amount": 0})
    state = core.load_state()[1]
    on_account = state.get("r_gamma", {}).get("on_account", "<gamma payment on account>")
    payment("refund", "CUSTOMER_REFUND", "gamma", "2026-11-18", 64, [(on_account, 64)])
    payment("p_midland", "VENDOR_PAYMENT", "midland", "2026-11-22", 1032,
            [(ref("ob_p1"), 600), (ref("pi1"), 480), (ref("scn1"), -48)])
    payment("p_bright", "VENDOR_PAYMENT", "bright", "2026-11-23", 200, [(ref("pi2"), 236), (ref("scn2"), -36)])


def other(key, kind, bank_key, date, account, total, vat):
    tax = round(total / 6, 2) if vat == STD else 0
    once(key, "/other_payments", "other_payment", {
        "transaction_type_id": kind, "date": date, "bank_account_id": bank(bank_key),
        "total_amount": total, "net_amount": round(total - tax, 2), "tax_amount": tax, "reference": key.upper(),
        "payment_lines": [{"ledger_account_id": acc(account), "details": key, "total_amount": total,
                           "net_amount": round(total - tax, 2), "tax_rate_id": vat, "tax_amount": tax}]})


def transfer(key, to, date, amount):
    once(key, "/bank_transfers", "bank_transfer", {
        "from_bank_account_id": bank("current"), "to_bank_account_id": bank(to),
        "date": date, "amount": amount, "reference": key.upper()})


def step_banking():
    other("walk_in", "OTHER_RECEIPT", "current", "2026-11-18", "sales", 120, STD)
    other("rent", "OTHER_PAYMENT", "current", "2026-11-24", "rent", 500, NONE)
    transfer("to_petty", "petty", "2026-11-25", 100)
    other("stationery", "OTHER_PAYMENT", "petty", "2026-11-26", "stationery", 24, STD)
    transfer("to_savings", "savings", "2026-11-27", 1000)
    other("charges", "OTHER_PAYMENT", "current", "2026-11-30", "bank_charges", 10, NONE)


def step_void():
    invoice("voidme", "alpha", "2026-11-25", [chairs(1)])
    state = core.load_state()[1]
    if not core.POSTING:
        print("  DRY   DELETE /sales_invoices/<voidme>  void_reason=Entered in error")
    elif not state["voidme"].get("voided"):
        core.send("DELETE", f"/sales_invoices/{state['voidme']['id']}", params={"void_reason": "Entered in error"})
        all_state, state = core.load_state()
        state["voidme"]["voided"] = True
        core.save_state(all_state)
        print("  OK    voided")


def journal(key, text, debit, credit_key, amount):
    once(key, "/journals", "journal", {
        "date": "2026-11-30", "reference": key.upper(), "description": text,
        "journal_lines": [
            {"ledger_account_id": acc(debit), "debit": amount, "credit": 0, "details": text, "include_on_tax_return": False},
            {"ledger_account_id": acc(credit_key), "debit": 0, "credit": amount, "details": text, "include_on_tax_return": False}]})


def step_adjust():
    once("damaged_lamp", "/stock_movements", "stock_movement", {
        "stock_item_id": ref("lamp"), "date": "2026-11-30", "quantity": -1, "cost_price": 15, "details": "Damaged"})
    credit("baddebt", "sales", "beta", "2026-11-30",
           [line("Write off QE1", acc("bad_debts"), 1, 120, vat=NONE)])
    once("alloc_baddebt", "/contact_allocations", "contact_allocation", {
        "transaction_type_id": "CUSTOMER_ALLOCATION", "contact_id": ref("beta"), "date": "2026-11-30",
        "allocated_artefacts": [{"artefact_id": ref("qe1"), "amount": 120},
                                {"artefact_id": ref("baddebt"), "amount": -120}]})
    journal("j_dep", "Depreciation", "depreciation", "acc_depreciation", 50)
    journal("j_accrual", "Accrued accountancy", "accountancy", "accruals", 200)
    journal("j_prepay", "Prepaid rent", "prepayments", "rent", 250)
    journal("j_openstock", "Remove opening stock", "opening_stock", "stock", 800)
    journal("j_closestock", "Closing stock", "stock", "closing_stock", 805)


# ---------- reporting ----------
def balances():
    totals = {}
    for e in fetch_all("/ledger_entries", to_date="2026-11-30", attributes="all"):
        if e.get("deleted"):
            continue
        a = e.get("ledger_account") or {}
        row = totals.setdefault(a.get("id"), [a.get("displayed_as", "?"), 0.0])
        row[1] += float(e.get("debit") or 0) - float(e.get("credit") or 0)
    return totals


def step_report():
    totals = balances()
    print(f"{'Account':50}{'Debit':>12}{'Credit':>12}")
    for name, v in sorted(totals.values()):
        if round(v, 2):
            print(f"{name[:50]:50}{max(v, 0):12.2f}{max(-v, 0):12.2f}")
    print(f"Net of all entries (should be 0.00): {sum(v for _, v in totals.values()):.2f}")


def step_verify():
    totals = balances()
    expected = {"stock": 805, "equipment": 3000, "acc_depreciation": -50, "prepayments": 250, "accruals": -200,
                "capital": -10000, "retained": -4400, "electricity": 150, "rent": 250, "stationery": 20,
                "bank_charges": 10, "depreciation": 50, "accountancy": 200, "bad_debts": 120}
    bad = 0
    for key, want in expected.items():
        got = round(totals.get(acc(key), ["", 0])[1], 2)
        bad += got != want
        print(f"  {'PASS' if got == want else 'FAIL'}  {key:18} expected {want:>10} got {got:>10}")
    for name, want in [("trade debtors", 80), ("trade creditors", -304), ("vat on sales", -272),
                       ("vat on purchases", 160), ("current account", 9790), ("savings", 1000), ("petty", 76)]:
        hits = [v for n, v in totals.values() if name in n.lower()]
        got = round(sum(hits), 2)
        ok = bool(hits) and got == want
        bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'}  {name:18} expected {want:>10} got {got if hits else 'no such account'}")
    for key, want in [("chair", 16), ("lamp", 11)]:
        got = get(f"/stock_items/{ref(key)}" if key in core.load_state()[1] else "/stock_items").get("quantity_in_stock")
        ok = got is not None and float(got) == want
        bad += not ok
        print(f"  {'PASS' if ok else 'FAIL'}  {key + ' quantity':18} expected {want:>10} got {got}")
    print("All checks passed." if not bad else f"{bad} check(s) failed. Run: py lab.py report")


def step_export():
    out = core.HERE / "exports"
    out.mkdir(exist_ok=True)
    for name in ["contacts", "sales_invoices", "purchase_invoices", "contact_payments", "ledger_entries"]:
        rows = fetch_all(f"/{name}", attributes="all")
        (out / f"{name}.json").write_text(json.dumps(rows, indent=2))
        print(f"  exports/{name}.json  {len(rows)} rows")


STEPS = {f.__name__[5:]: f for f in [
    step_check, step_businesses, step_map, step_accounts, step_banks, step_contacts, step_items, step_opening,
    step_purchases, step_sales, step_credits, step_money, step_banking, step_void, step_adjust,
    step_report, step_verify, step_export]}
READ_ONLY = {"check", "businesses", "map", "report", "verify", "export"}


def run(name, post=False):
    if post and name not in READ_ONLY:
        core.confirm_business()
    try:
        STEPS[name]()
    finally:
        core.POSTING = False


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] not in STEPS:
        sys.exit("Usage: py lab.py <step> [--post]\nSteps: " + " ".join(STEPS))
    run(args[0], "--post" in args)
