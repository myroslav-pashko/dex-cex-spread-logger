"""Public data only: CEX perpetuals (+ Hyperliquid) and DEX aggregator quotes. No keys."""
import re
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from config import RPC, SOL_TX_USD, STABLE

S = requests.Session()
S.headers["User-Agent"] = "t2-dex-logger/1.0"


def _req(method, url, **kw):
    last = None
    for i in range(3):
        try:
            r = S.request(method, url, timeout=10, **kw)
            if r.status_code == 429:          # rate limit -> back off
                time.sleep(2 + 3 * i)
                last = RuntimeError(f"429 {url}")
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            last = e
            time.sleep(1 + i)
    raise last


def get(url, **kw):
    return _req("GET", url, **kw)


def post(url, body, **kw):
    return _req("POST", url, json=body, **kw)


# ---------- ticker normalisation (1000PEPE, 1MBABYDOGE, kPEPE) ----------
_PREFIX = re.compile(r"^(1000000|100000|10000|1000|1M|k)([A-Z0-9]{2,})$")
_MULT = {"1000000": 1e6, "100000": 1e5, "10000": 1e4, "1000": 1e3, "1M": 1e6, "k": 1e3}


def norm(base):
    """'1000PEPE' -> ('PEPE', 1000). The perp price is divided by the multiplier."""
    m = _PREFIX.match(base)
    if m:
        return m.group(2), _MULT[m.group(1)]
    return base.upper(), 1.0


def _pos(x):
    try:
        v = float(x)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _add(out, raw_base, bid, ask, fr=None):
    base, mult = norm(raw_base)
    bid, ask = _pos(bid), _pos(ask)
    if bid and ask:
        out[base] = {"bid": bid / mult, "ask": ask / mult, "fr": _num(fr)}


# ---------- perps: base -> {bid, ask, fr}, ONE request per venue ----------
def binance():
    out = {}
    fr = {x["symbol"]: x.get("lastFundingRate")
          for x in get("https://fapi.binance.com/fapi/v1/premiumIndex")}
    for x in get("https://fapi.binance.com/fapi/v1/ticker/bookTicker"):
        s = x["symbol"]
        if s.endswith("USDT"):
            _add(out, s[:-4], x["bidPrice"], x["askPrice"], fr.get(s))
    return out


def bybit():
    out = {}
    d = get("https://api.bybit.com/v5/market/tickers", params={"category": "linear"})
    for x in d["result"]["list"]:
        s = x["symbol"]
        if s.endswith("USDT"):
            _add(out, s[:-4], x.get("bid1Price"), x.get("ask1Price"), x.get("fundingRate"))
    return out


def okx():
    out = {}
    d = get("https://www.okx.com/api/v5/market/tickers", params={"instType": "SWAP"})
    for x in d["data"]:
        i = x["instId"]
        if i.endswith("-USDT-SWAP"):
            _add(out, i[:-10], x.get("bidPx"), x.get("askPx"))   # OKX funding is per-instrument only — skipped
    return out


def bitget():
    out = {}
    d = get("https://api.bitget.com/api/v2/mix/market/tickers",
            params={"productType": "USDT-FUTURES"})
    for x in d["data"]:
        s = x["symbol"]
        if s.endswith("USDT"):
            _add(out, s[:-4], x.get("bidPr"), x.get("askPr"), x.get("fundingRate"))
    return out


def gate():
    out = {}
    for x in get("https://api.gateio.ws/api/v4/futures/usdt/tickers"):
        c = x["contract"]
        if c.endswith("_USDT"):
            _add(out, c[:-5], x.get("highest_bid"), x.get("lowest_ask"), x.get("funding_rate"))
    return out


def mexc():
    out = {}
    d = get("https://contract.mexc.com/api/v1/contract/ticker")
    for x in d["data"]:
        s = x["symbol"]
        if s.endswith("_USDT"):
            _add(out, s[:-5], x.get("bid1"), x.get("ask1"), x.get("fundingRate"))
    return out


def hyperliquid():
    out = {}
    meta, ctxs = post("https://api.hyperliquid.xyz/info", {"type": "metaAndAssetCtxs"})
    for u, c in zip(meta["universe"], ctxs):
        imp = c.get("impactPxs") or [None, None]        # depth-aware impact prices
        _add(out, u["name"], imp[0], imp[1], c.get("funding"))   # hourly funding!
    return out


VENUES = {
    "binance": binance, "bybit": bybit, "okx": okx, "bitget": bitget,
    "gate": gate, "mexc": mexc, "hyperliquid": hyperliquid,
}


def fetch_all(venues=VENUES):
    """Snapshot of all venues in parallel. A failing venue is skipped."""
    snaps = {}
    with ThreadPoolExecutor(len(venues)) as ex:
        futs = {name: ex.submit(fn) for name, fn in venues.items()}
        for name, f in futs.items():
            try:
                snaps[name] = f.result()
            except Exception as e:
                print(f"[warn] {name}: {e}")
    return snaps


# ---------- DEX ----------
def token_decimals(chain, addr):
    if chain == "solana":
        r = post(RPC[chain], {"jsonrpc": "2.0", "id": 1,
                              "method": "getTokenSupply", "params": [addr]})
        return int(r["result"]["value"]["decimals"])
    r = post(RPC[chain], {"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                          "params": [{"to": addr, "data": "0x313ce567"}, "latest"]})
    return int(r["result"], 16)


def quote(chain, token_in, token_out, amount_raw):
    """Executable aggregator quote: (amount_out_raw, gas_usd)."""
    if chain == "solana":
        d = get("https://lite-api.jup.ag/swap/v1/quote", params={
            "inputMint": token_in, "outputMint": token_out,
            "amount": str(amount_raw), "slippageBps": 50})
        return int(d["outAmount"]), SOL_TX_USD
    d = get(f"https://aggregator-api.kyberswap.com/{chain}/api/v1/routes",
            params={"tokenIn": token_in, "tokenOut": token_out, "amountIn": str(amount_raw)},
            headers={"x-client-id": "t2-dex-logger"})
    rs = d["data"]["routeSummary"]
    return int(rs["amountOut"]), float(rs.get("gasUsd") or 0)


def dex_prices(chain, addr, decimals, size_usd):
    """Buy and sell price of the token on DEX for size_usd (slippage included)."""
    stable, sdec = STABLE[chain]
    out_raw, g1 = quote(chain, stable, addr, int(size_usd * 10 ** sdec))
    tokens = out_raw / 10 ** decimals
    if tokens <= 0:
        raise ValueError("empty quote")
    back_raw, g2 = quote(chain, addr, stable, out_raw)
    buy_px = size_usd / tokens
    sell_px = (back_raw / 10 ** sdec) / tokens
    return buy_px, sell_px, (g1 + g2) / 2
