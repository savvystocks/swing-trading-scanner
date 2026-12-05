"""Read-only probe of the owner's OANDA UK demo (OANDA Europe) account: practice host only, places nothing.
Prints what the token can see and whether the index CFDs the DIP book needs are tradeable, with their financing."""
import collections
import os
import sys

import requests

HOST = "https://api-fxpractice.oanda.com"
WANT = ("SPX500_USD", "NAS100_USD", "US30_USD", "XAU_USD")


def get(path, h):
    r = requests.get(HOST + path, headers=h, timeout=30)
    if r.status_code >= 400:
        print(f"GET {path.split('?')[0]} -> HTTP {r.status_code}: {r.text[:200]}")
        return None
    return r.json()


def main():
    tok, want = os.environ.get("OANDA_UK_API_TOKEN", ""), os.environ.get("OANDA_UK_ACCOUNT_ID", "")
    if not tok:
        print("PROBE: the OANDA_UK_API_TOKEN secret is missing")
        return 1
    h = {"Authorization": "Bearer " + tok}
    acc = get("/v3/accounts", h)
    if acc is None:
        print("PROBE: the token was refused by the practice server")
        return 1
    ids = [a["id"] for a in acc.get("accounts", [])]
    divs = sorted({i.split("-")[1] for i in ids if i.count("-") == 3})
    print(f"accounts on this token: {len(ids)}; division codes: {divs}")
    aid = want if want in ids else (ids[0] if ids else "")
    if want and want not in ids:
        print("note: OANDA_UK_ACCOUNT_ID is not one of this token's accounts; probing its first account")
    if not aid:
        print("PROBE: no account on this token")
        return 1
    s = (get(f"/v3/accounts/{aid}/summary", h) or {}).get("account", {})
    print(f"currency {s.get('currency')}, balance {s.get('balance')}, hedgingEnabled {s.get('hedgingEnabled')}, "
          f"marginRate {s.get('marginRate')}, openTradeCount {s.get('openTradeCount')}")
    ins = (get(f"/v3/accounts/{aid}/instruments", h) or {}).get("instruments", [])
    print(f"tradeable instruments: {len(ins)}; by type: {dict(collections.Counter(i.get('type') for i in ins))}")
    by = {i["name"]: i for i in ins}
    for n in WANT:
        i = by.get(n)
        if not i:
            print(f"{n}: NOT tradeable on this account")
            continue
        f = i.get("financing", {})
        print(f"{n}: tradeable; displayPrecision {i.get('displayPrecision')}, tradeUnitsPrecision {i.get('tradeUnitsPrecision')}, "
              f"minimumTradeSize {i.get('minimumTradeSize')}, marginRate {i.get('marginRate')}, "
              f"financing long {f.get('longRate')} short {f.get('shortRate')}, "
              f"days {[(d.get('dayOfWeek'), d.get('daysCharged')) for d in f.get('financingDaysOfWeek', [])]}")
    have = [n for n in ("SPX500_USD", "NAS100_USD") if n in by]
    if have:
        p = get(f"/v3/accounts/{aid}/pricing?instruments={','.join(have)}", h) or {}
        for q in p.get("prices", []):
            b, a = float(q["bids"][0]["price"]), float(q["asks"][0]["price"])
            print(f"{q['instrument']}: bid {b} ask {a} spread {a - b:.2f} tradeable {q.get('tradeable')}")
    ok = len(have) == 2
    print("PROBE: " + ("US500 and US100 ARE tradeable here" if ok else "US500 and US100 are NOT both tradeable here"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
