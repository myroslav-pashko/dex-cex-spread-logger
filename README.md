# dex-cex-spread-logger

Read-only research tool: measures whether mid/low-cap tokens trade at a different price on DEXs than on centralized perpetual futures — **after** realistic costs. No API keys, no trading.

## What it compares

- **DEX side:** executable aggregator quotes for a fixed trade size (Jupiter on Solana, KyberSwap on Ethereum, Base, Arbitrum, BSC). The quote already includes pool fees and price impact; the logger quotes both buy and sell, so the DEX round-trip cost is measured, not assumed.
- **CEX side:** best bid/ask of USDT perpetuals on Binance, Bybit, OKX, Bitget, Gate, MEXC and Hyperliquid — one request per venue per cycle.

Two directions are logged every cycle:

| Side | Trade | Gross spread |
| --- | --- | --- |
| A | buy on DEX, short the perp | `perp_bid / dex_buy − 1` |
| B | sell on DEX (needs inventory), long the perp | `dex_sell / perp_ask − 1` |

**Net** = gross − half the DEX round trip (exit cost) − gas in and out − perp taker fee × 2.

## Pipeline

```bash
pip install -r requirements.txt
python discover.py     # 1. find tokens with a perp AND a real DEX pool -> candidates.csv
python logger.py       # 2. log spreads every 60 s -> data/YYYY-MM-DD.csv
python analyze.py      # 3. episodes above 0.5 / 1 / 2 % net, how often, how long -> summary.csv
```

## Data-quality traps it handles

- **Clone tokens with fake liquidity.** Many scam tokens copy a ticker and show huge "liquidity" by pairing with a worthless quote token. Discovery counts only pools quoted in real assets (USDC, USDT, SOL, ETH, BNB…), requires real 24h volume, and rejects tokens whose DEX price is more than 3% from the CEX price.
- **Contract multipliers.** `1000PEPE`, `1MBABYDOGE`, `kPEPE` are normalised to per-coin prices.
- **Funding intervals differ** (Hyperliquid hourly, most venues 8h); raw rates are stored per venue.
- **A failing venue** is skipped for the cycle instead of stopping the logger.

## Reading the result

`median_min` (how long an episode lasts) matters most. Spreads that close within 1–2 minutes belong to latency-optimised bots; spreads that persist for 10+ minutes may be tradeable for a slower strategy.

## License

MIT
