"""Step 1: find mid/low-cap coins that have both a CEX perpetual and a liquid DEX pool.
Output: candidates.csv — verify token addresses manually before running the logger."""
import csv
import statistics
import time

from config import (MAJORS, MAX_PRICE_DEV, MIN_LIQ_USD, MIN_VOL_USD, PRIMARY_VENUES,
                    QUOTES, STABLE)
from venues import fetch_all, get, token_decimals


def main():
    snaps = fetch_all()
    mids = {}                                   # base -> {venue: mid}
    for v, snap in snaps.items():
        for b, q in snap.items():
            mids.setdefault(b, {})[v] = (q["bid"] + q["ask"]) / 2

    bases = sorted(b for b, vs in mids.items()
                   if b not in MAJORS and PRIMARY_VENUES & vs.keys())
    print(f"Perp candidates: {len(bases)}. Searching DexScreener pools...")

    rows = []
    for n, b in enumerate(bases, 1):
        if len(b) < 2:                          # DexScreener rejects one-letter queries
            continue
        try:
            d = get("https://api.dexscreener.com/latest/dex/search", params={"q": b})
        except Exception as e:
            print(f"[warn] {b}: {e}")
            continue
        cex_mid = statistics.median(mids[b].values())

        tokens = {}                             # (chain, addr) -> aggregate over all pools of the token
        for p in d.get("pairs") or []:
            if p.get("chainId") not in STABLE:
                continue
            if p["baseToken"]["symbol"].upper() != b:
                continue
            if p["quoteToken"]["symbol"].upper() not in QUOTES:
                continue
            key = (p["chainId"], p["baseToken"]["address"])
            t = tokens.setdefault(key, {"liq": 0.0, "vol": 0.0, "px": None, "top": 0.0, "dex": ""})
            liq = (p.get("liquidity") or {}).get("usd") or 0
            t["liq"] += liq
            t["vol"] += (p.get("volume") or {}).get("h24") or 0
            if liq > t["top"] and p.get("priceUsd"):
                t.update(top=liq, px=float(p["priceUsd"]), dex=p.get("dexId", ""))

        good = []
        for (chain, addr), t in tokens.items():
            if t["liq"] < MIN_LIQ_USD or t["vol"] < MIN_VOL_USD or not t["px"]:
                continue
            dev = t["px"] / cex_mid - 1
            good.append((abs(dev) <= MAX_PRICE_DEV, t["liq"], chain, addr, t, dev))
        if good:
            ok, liq, chain, addr, t, dev = max(good)          # price match first, then liquidity
            rows.append({
                "enabled": 1 if ok else 0,
                "symbol": b, "chain": chain, "address": addr, "decimals": "",
                "dex_liq_usd": round(liq), "dex_vol24_usd": round(t["vol"]), "top_dex": t["dex"],
                "dex_vs_cex_pct": round(dev * 100, 2),
                "cex_venues": " ".join(sorted(mids[b])),
                "note": "" if ok else "PRICE MISMATCH — probably a different token",
            })
        if n % 25 == 0:
            print(f"  {n}/{len(bases)}, found {len(rows)}")
        time.sleep(0.25)                                     # DexScreener limit ~300 req/min

    print("Fetching token decimals...")
    for r in rows:
        if r["enabled"]:
            try:
                r["decimals"] = token_decimals(r["chain"], r["address"])
            except Exception as e:
                r["enabled"], r["note"] = 0, f"decimals error: {e}"

    rows.sort(key=lambda r: (-r["enabled"], -r["dex_liq_usd"]))
    with open("candidates.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["symbol"])
        w.writeheader()
        w.writerows(rows)
    print(f"Done: {len(rows)} coins -> candidates.csv "
          f"({sum(r['enabled'] for r in rows)} with enabled=1)")


if __name__ == "__main__":
    main()
