# ===== DEX-CEX logger settings =====

SIZE_USD = 2000          # test trade size on DEX, USD
INTERVAL_SEC = 60        # seconds between cycles
MAX_COINS = 20           # how many coins from candidates.csv to log
ALERT_PCT = 1.0          # print to console when net spread is above this (%)

# Discovery
MIN_LIQ_USD = 100_000    # minimum token liquidity on DEX
MIN_VOL_USD = 50_000     # minimum 24h pool volume (fake pools show huge "liquidity" and no volume)
MAX_PRICE_DEV = 0.03     # DEX price within ±3% of CEX (filters same-ticker clone tokens)
PRIMARY_VENUES = {"binance", "bybit"}   # coin must have a perp on at least one of these

# Count only pools paired with real assets — clones inflate "liquidity" with a fake quote token
QUOTES = {"USDC", "USDT", "SOL", "WSOL", "ETH", "WETH", "BNB", "WBNB", "USD1", "CBBTC", "WBTC"}

# Logger uses coins with DEX liquidity in this range (mid/low-cap zone)
LOG_MIN_LIQ = 200_000
LOG_MAX_LIQ = 20_000_000

MAJORS = {
    "BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "TRX", "TON", "AVAX", "LINK",
    "DOT", "LTC", "BCH", "USDC", "USDT", "DAI", "FDUSD", "WBTC", "WETH", "SUI",
    # stablecoins and gold — out of scope
    "USDE", "USD1", "PYUSD", "RLUSD", "USDD", "TUSD", "XAUT", "PAXG",
}

# Perp taker fees, % (adjust to your fee tier)
TAKER_PCT = {
    "binance": 0.05, "bybit": 0.055, "okx": 0.05, "bitget": 0.06,
    "gate": 0.05, "mexc": 0.04, "hyperliquid": 0.045,
}

SOL_TX_USD = 0.02        # approximate Solana tx cost incl. priority fee

# Stablecoin used to quote the DEX: (address, decimals)
STABLE = {
    "solana":   ("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", 6),   # USDC
    "ethereum": ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", 6),      # USDC
    "base":     ("0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", 6),      # USDC
    "arbitrum": ("0xaf88d065e77c8cC2239327C5EDb3A432268e5831", 6),      # USDC
    "bsc":      ("0x55d398326f99059fF775485246999027B3197955", 18),     # USDT
}

RPC = {
    "solana":   "https://api.mainnet-beta.solana.com",
    "ethereum": "https://ethereum-rpc.publicnode.com",
    "base":     "https://mainnet.base.org",
    "arbitrum": "https://arb1.arbitrum.io/rpc",
    "bsc":      "https://bsc-dataseed.bnbchain.org",
}
