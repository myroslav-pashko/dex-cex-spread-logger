"""Step 3: after a week of logging — where the spread after costs exceeded a threshold, and for how long."""
import glob
import sys

import pandas as pd

from config import INTERVAL_SEC

THRESHOLDS = [0.5, 1.0, 2.0]


def episodes(g, col, thr):
    """Episode = consecutive samples with net > thr (a data gap > 3 intervals breaks the episode)."""
    g = g.sort_values("ts")
    on = g[col] > thr
    gap = g["ts"].diff().dt.total_seconds().fillna(0) > 3 * INTERVAL_SEC
    eid = ((on != on.shift()) | gap).cumsum()
    res = []
    for _, e in g[on].groupby(eid[on]):
        dur = (e["ts"].iloc[-1] - e["ts"].iloc[0]).total_seconds() + INTERVAL_SEC
        res.append((dur / 60, e[col].max()))
    return res


def main():
    files = sorted(glob.glob("data/*.csv"))
    if not files:
        sys.exit("No data in data/")
    df = pd.concat(pd.read_csv(f) for f in files)
    df["ts"] = pd.to_datetime(df["ts"])
    hours = (df["ts"].max() - df["ts"].min()).total_seconds() / 3600
    print(f"Period: {hours:.1f} h, samples: {len(df)}, coins: {df['symbol'].nunique()}\n")

    rows = []
    for (sym, venue), g in df.groupby(["symbol", "venue"]):
        for col, side in [("net_buy_dex", "A: buy DEX/short"), ("net_sell_dex", "B: sell DEX/long")]:
            for thr in THRESHOLDS:
                ep = episodes(g, col, thr)
                if ep:
                    durs = [d for d, _ in ep]
                    rows.append({
                        "symbol": sym, "venue": venue, "side": side, "thr_%": thr,
                        "episodes": len(ep),
                        "per_day": round(len(ep) / max(hours / 24, 1e-9), 2),
                        "median_min": round(pd.Series(durs).median(), 1),
                        "max_net_%": round(max(m for _, m in ep), 2),
                        "avg_funding": g["funding"].mean(),
                        "dex_rt_cost_%": round(g["dex_rt_cost"].median(), 2),
                    })

    if not rows:
        print("No episodes above thresholds — no edge after costs.")
        return
    out = pd.DataFrame(rows).sort_values(["thr_%", "episodes"], ascending=[False, False])
    out.to_csv("summary.csv", index=False)
    pd.set_option("display.width", 200)
    for thr in THRESHOLDS:
        part = out[out["thr_%"] == thr].head(20)
        if len(part):
            print(f"=== net > {thr}% ===")
            print(part.drop(columns="thr_%").to_string(index=False), "\n")
    print("Full table: summary.csv")


if __name__ == "__main__":
    main()
