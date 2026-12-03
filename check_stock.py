#!/usr/bin/env python3
"""Check live Digi-Key stock and pricing for every line in the BOM.

Reads CouchBot_DigiKey_BOM.csv (columns Quantity, DigiKey_PN, MPN, References)
and queries the Digi-Key Product Information V4 API.

Credentials come from the environment, never from this file:
    export DIGIKEY_CLIENT_ID="..."
    export DIGIKEY_CLIENT_SECRET="..."

Usage:
    python3 check_stock.py [path/to/bom.csv]
Exit code is 1 if any line is short, backordered, or not orderable.
"""
import csv
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.digikey.com"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BOM = os.path.join(HERE, "CouchBot_DigiKey_BOM.csv")


def get_token(cid, secret):
    data = urllib.parse.urlencode({
        "client_id": cid,
        "client_secret": secret,
        "grant_type": "client_credentials",
    }).encode()
    req = urllib.request.Request(f"{API}/v1/oauth2/token", data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]


def product_details(pn, token, cid):
    url = f"{API}/products/v4/search/{urllib.parse.quote(pn, safe='')}/productdetails"
    req = urllib.request.Request(url)
    for k, v in {
        "Authorization": f"Bearer {token}",
        "X-DIGIKEY-Client-Id": cid,
        "X-DIGIKEY-Locale-Site": "US",
        "X-DIGIKEY-Locale-Language": "en",
        "X-DIGIKEY-Locale-Currency": "USD",
        "Accept": "application/json",
    }.items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("Product") or {}


def unit_price(pricing, qty):
    """Unit price at the highest price break <= qty."""
    best = None
    for p in sorted(pricing or [], key=lambda p: p.get("BreakQuantity", 0)):
        if p.get("BreakQuantity", 0) <= qty:
            best = p.get("UnitPrice")
    if best is None and pricing:
        best = pricing[0].get("UnitPrice")
    return best


def check_line(row, token, cid):
    pn = (row.get("DigiKey_PN") or "").strip()
    mpn = (row.get("MPN") or "").strip()
    qty = int(row["Quantity"])
    query = pn if pn.endswith("-ND") else mpn
    prod = product_details(query, token, cid)

    status = (prod.get("ProductStatus") or {}).get("Status", "?")
    total = prod.get("QuantityAvailable", 0) or 0
    lead = prod.get("ManufacturerLeadWeeks") or "?"
    variations = prod.get("ProductVariations") or []

    # Prefer the exact Digi-Key PN we order; otherwise the cut-tape variation.
    var = next((v for v in variations if v.get("DigiKeyProductNumber") == pn), None)
    if var is None:
        var = next((v for v in variations
                    if "Cut Tape" in ((v.get("PackageType") or {}).get("Name") or "")), None)
    if var is None and variations:
        var = variations[0]

    if var:
        avail = var.get("QuantityAvailableforPackageType", total) or 0
        price = unit_price(var.get("StandardPricing"), qty)
        moq = var.get("MinimumOrderQuantity", 1) or 1
        dk = var.get("DigiKeyProductNumber", query)
    else:
        avail, price, moq, dk = total, prod.get("UnitPrice"), 1, query

    problems = []
    if not prod:
        problems.append("NOT FOUND")
    if prod.get("Discontinued") or status.lower().startswith(("obsolete", "discontinued")):
        problems.append(status.upper())
    elif prod.get("EndOfLife") or "last time" in status.lower():
        problems.append("END OF LIFE")
    if avail < qty:
        backorder = "NO BACKORDER" if prod.get("BackOrderNotAllowed") else "backorder OK"
        problems.append(f"SHORT ({avail} in stock, need {qty}; {backorder})")
    if qty < moq:
        problems.append(f"MOQ {moq}")

    return dict(refs=row.get("References", ""), dk=dk, qty=qty, avail=avail,
                price=price, lead=lead, status=status, problems=problems)


def main():
    cid = os.environ.get("DIGIKEY_CLIENT_ID")
    secret = os.environ.get("DIGIKEY_CLIENT_SECRET")
    if not cid or not secret:
        sys.exit("Set DIGIKEY_CLIENT_ID and DIGIKEY_CLIENT_SECRET in your environment first.")

    bom = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BOM
    rows = list(csv.DictReader(open(bom, newline="")))
    token = get_token(cid, secret)

    results, bad, total_cost = [], 0, 0.0
    for row in rows:
        try:
            r = check_line(row, token, cid)
        except urllib.error.HTTPError as e:
            r = dict(refs=row.get("References", ""), dk=row.get("DigiKey_PN") or row.get("MPN"),
                     qty=int(row["Quantity"]), avail=0, price=None, lead="?", status="?",
                     problems=[f"API error {e.code}"])
        results.append(r)
        if r["problems"]:
            bad += 1
        if r["price"] is not None:
            total_cost += r["price"] * r["qty"]

    w = max(len(r["dk"]) for r in results)
    print(f"{'Refs':<12} {'Digi-Key PN':<{w}} {'Qty':>4} {'Stock':>9} {'Unit $':>8} {'Lead wk':>7}  Status")
    for r in results:
        price = f"{r['price']:.4f}" if r["price"] is not None else "?"
        flag = "OK" if not r["problems"] else "!! " + "; ".join(r["problems"])
        print(f"{r['refs'][:12]:<12} {r['dk']:<{w}} {r['qty']:>4} {r['avail']:>9} {price:>8} {str(r['lead']):>7}  {flag}")
    print(f"\nEstimated total: ${total_cost:.2f}   Lines with problems: {bad}/{len(results)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
