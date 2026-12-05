"""Read-only probe of an OANDA practice token: practice host only, places nothing. For every account the token
reaches it prints the division code, currency, hedging flag, tradeable instruments by type, and whether the index CFDs
the DIP book needs are tradeable, with their precision, minimum size, margin and financing."""
import collections
import os
import sys

import requests

HOST = "https://api-fxpractice.oanda.com"
WANT = ("SPX500_USD", "NAS100_USD", "US30_USD", "XAU_USD")


def get(path, h):
    r = requests.get(HOST + path, headers=h, timeout=30)
    if r.status_code >= 400:
        print(f"GET {path.split('?')[0].split('/accounts/')[0]} -> HTTP {r.status_code}: {r.text[:200]}")
        return None
    return r.json()


def probe(aid, h):
    div = aid.split("-")[1] if aid.count("-") == 3 else "?"
    s = (get(f"/v3/accounts/{aid}/summary", h) or {}).get("account", {})
    print(f"\naccount ...{aid[-7:]} (division code {div}): currency {s.get('currency')}, balance {s.get('balance')}, "
          f"hedgingEnabled {s.get('hedgingEnabled')}, marginRate {s.get('marginRate')}")
    ins = (get(f"/v3/accounts/{aid}/instruments", h) or {}).get("instruments", [])
    print(f"  tradeable instruments: {len(ins)}; by type: {dict(collections.Counter(i.get('type') for i in ins))}")
    by = {i["name"]: i for i in ins}
    for n in WANT:
        i = by.get(n)
        if not i:
            print(f"  {n}: NOT tradeable on this account")
            continue
        f = i.get("financing", {})
        print(f"  {n}: tradeable; displayPrecision {i.get('displayPrecision')}, tradeUnitsPrecision {i.get('tradeUnitsPrecision')}, "
              f"minimumTradeSize {i.get('minimumTradeSize')}, marginRate {i.get('marginRate')}, "
              f"financing long {f.get('longRate')} short {f.get('shortRate')}, "
              f"days {[(d.get('dayOfWeek'), d.get('daysCharged')) for d in f.get('financingDaysOfWeek', [])]}")
    have = [n for n in ("SPX500_USD", "NAS100_USD") if n in by]
    if have:
        p = get(f"/v3/accounts/{aid}/pricing?instruments={','.join(have)}", h) or {}
        for q in p.get("prices", []):
            b, a = float(q["bids"][0]["price"]), float(q["asks"][0]["price"])
            print(f"  {q['instrument']}: bid {b} ask {a} spread {a - b:.2f} tradeable {q.get('tradeable')}")
    return len(have) == 2


def main():
    tok, src = os.environ.get("OANDA_UK_API_TOKEN", ""), "OANDA_UK_API_TOKEN"
    if not tok:
        tok, src = os.environ.get("OANDA_API_TOKEN", ""), "OANDA_API_TOKEN (the existing token; no UK secret is set)"
    if not tok:
        print("PROBE: no token secret is set")
        return 1
    print(f"token used: {src}")
    h = {"Authorization": "Bearer " + tok}
    acc = get("/v3/accounts", h)
    if acc is None:
        print("PROBE: the token was refused by the practice server")
        return 1
    ids = [a["id"] for a in acc.get("accounts", [])]
    print(f"accounts this token reaches: {len(ids)}; division codes: {sorted({i.split('-')[1] for i in ids if i.count('-') == 3})}")
    ok = [aid for aid in ids[:10] if probe(aid, h)]
    print("\nPROBE: " + (f"US500 and US100 ARE tradeable on account(s) ...{', ...'.join(a[-7:] for a in ok)}" if ok
                         else "US500 and US100 are NOT tradeable on any account this token reaches"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
