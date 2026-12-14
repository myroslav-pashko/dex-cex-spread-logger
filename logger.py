"""Step 2: read-only logger of DEX <-> CEX perpetual spreads. No trading, no API keys.
Writes data/YYYY-MM-DD.csv. Stop with Ctrl+C."""
import csv
import os
import time
from datetime import datetime, timezone

from config import (ALERT_PCT, INTERVAL_SEC, LOG_MAX_LIQ, LOG_MIN_LIQ, MAX_COINS,
                    SIZE_USD, TAKER_PCT)
from venues import dex_prices, fetch_all

FIELDS = ["ts", "symbol", "chain", "venue", "cex_bid", "cex_ask", "dex_buy", "dex_sell",
          "gross_buy_dex", "gross_sell_dex", "net_buy_dex", "net_sell_dex",
          "dex_rt_cost", "gas_usd", "funding"]


def load_coins():
    with open("candidates.csv") as f:
        coins = [r for r in csv.DictReader(f)
                 if r["enabled"] == "1" and r["decimals"]
                 and LOG_MIN_LIQ <= float(r["dex_liq_usd"]) <= LOG_MAX_LIQ]
    return coins[:MAX_COINS]


def writer_for(day):
    os.makedirs("data", exist_ok=True)
    path = f"data/{day}.csv"
    new = not os.path.exists(path)
    f = open(path, "a", newline="")
    w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader()
    return f, w


def cycle(coins, w):
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    snaps = fetch_all()
    for c in coins:
        try:
            buy, sell, gas = dex_prices(c["chain"], c["address"], int(c["decimals"]), SIZE_USD)
        except Exception as e:
            print(f"[warn] DEX {c['symbol']}: {e}")
            continue
        # venue-independent costs: exiting the DEX leg (half the round trip) + gas in and out
        dex_rt = (buy / sell - 1) * 100
        fixed = dex_rt / 2 + 2 * gas / SIZE_USD * 100

        for venue, snap in snaps.items():
            q = snap.get(c["symbol"])
            if not q:
                continue
            g_a = (q["bid"] / buy - 1) * 100      # A: buy on DEX, short the perp
            g_b = (sell / q["ask"] - 1) * 100     # B: sell on DEX (needs inventory), long the perp
            cost = fixed + 2 * TAKER_PCT.get(venue, 0.06)
            row = {
                "ts": ts, "symbol": c["symbol"], "chain": c["chain"], "venue": venue,
                "cex_bid": q["bid"], "cex_ask": q["ask"], "dex_buy": buy, "dex_sell": sell,
                "gross_buy_dex": round(g_a, 4), "gross_sell_dex": round(g_b, 4),
                "net_buy_dex": round(g_a - cost, 4), "net_sell_dex": round(g_b - cost, 4),
                "dex_rt_cost": round(dex_rt, 4), "gas_usd": round(gas, 4), "funding": q["fr"],
            }
            w.writerow(row)
            best = max(row["net_buy_dex"], row["net_sell_dex"])
            if best >= ALERT_PCT:
                side = "BUY DEX / SHORT" if row["net_buy_dex"] >= row["net_sell_dex"] else "SELL DEX / LONG"
                print(f"{ts} {c['symbol']:>10} {venue:<11} {side}  net {best:.2f}%")


def main():
    coins = load_coins()
    print(f"Logging {len(coins)} coins: {', '.join(c['symbol'] for c in coins)}")
    while True:
        t0 = time.time()
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        f, w = writer_for(day)
        try:
            cycle(coins, w)
        except Exception as e:
            print(f"[error] cycle: {e}")
        finally:
            f.close()
        time.sleep(max(0, INTERVAL_SEC - (time.time() - t0)))


if __name__ == "__main__":
    main()
