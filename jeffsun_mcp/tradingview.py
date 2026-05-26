"""TradingView API clients.

Three independent surfaces:

1. **Scanner endpoint** (`scanner.tradingview.com`) — public, no auth, bulk
   technicals for any symbol. Used by TradingView's own screener.
2. **Watchlist endpoints** (`www.tradingview.com/api/v1/...`) — requires
   your `sessionid` cookie (set TV_SESSIONID env var). Unofficial.
3. **WebSocket OHLCV** via the `tvDatafeed` package — historical bars at
   any interval. Optional; tool returns a helpful error if not installed.
"""
from __future__ import annotations

import os
from typing import Any

import httpx

SCANNER_URL = "https://scanner.tradingview.com/{market}/scan"
_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
    ),
    "Origin": "https://www.tradingview.com",
    "Referer": "https://www.tradingview.com/",
    "Accept": "application/json",
    "Content-Type": "application/json",
}
DEFAULT_COLUMNS = [
    "name", "close", "volume", "average_volume_10d_calc",
    "ATR", "SMA50", "SMA200",
    "change", "gap", "High.D", "Low.D",
    "sector", "industry", "market_cap_basic",
    "relative_volume_10d_calc",
]


# ---------------------------------------------------------------------------
# 1. Public scanner
# ---------------------------------------------------------------------------

async def search_symbols(query: str, limit: int = 20) -> list[dict]:
    url = "https://symbol-search.tradingview.com/symbol_search/"
    params = {"text": query, "type": "stock,etf", "hl": "1", "lang": "en"}
    async with httpx.AsyncClient(timeout=10, headers=_BROWSER_HEADERS) as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.json()[:limit]


async def get_technicals(symbols: list[str], market: str = "america") -> list[dict]:
    """Pull a fixed column set for the given symbols.
    `symbols` are bare tickers (NVDA) — exchange prefix is auto-resolved by TV.
    """
    body = {
        "symbols": {"tickers": [_normalize(s) for s in symbols], "query": {"types": []}},
        "columns": DEFAULT_COLUMNS,
    }
    async with httpx.AsyncClient(timeout=15, headers=_BROWSER_HEADERS) as c:
        r = await c.post(SCANNER_URL.format(market=market), json=body)
        r.raise_for_status()
        rows = r.json().get("data", [])
    out: list[dict] = []
    for row in rows:
        vals = row.get("d", [])
        out.append(dict(zip(DEFAULT_COLUMNS, vals)) | {"symbol": row.get("s")})
    return out


def _normalize(sym: str) -> str:
    """TV scanner expects `EXCHANGE:TICKER`. If user passes just a ticker,
    let TV resolve it via the special syntax 'TICKER' (it usually does)."""
    return sym if ":" in sym else sym


# ---------------------------------------------------------------------------
# 2. Authenticated watchlists
# ---------------------------------------------------------------------------

def _auth_cookies() -> dict[str, str]:
    sid = os.environ.get("TV_SESSIONID")
    if not sid:
        raise RuntimeError(
            "TV_SESSIONID env var not set. Log into TradingView in your browser, "
            "copy the `sessionid` cookie value, and export TV_SESSIONID=<value>."
        )
    cookies = {"sessionid": sid}
    if dev := os.environ.get("TV_DEVICE_T"):
        cookies["device_t"] = dev
    return cookies


async def list_watchlists() -> list[dict]:
    url = "https://www.tradingview.com/api/v1/symbols_list/custom/"
    async with httpx.AsyncClient(timeout=10, headers=_BROWSER_HEADERS) as c:
        r = await c.get(url, cookies=_auth_cookies())
        r.raise_for_status()
        return r.json()


async def get_watchlist(watchlist_id: int | str) -> list[str]:
    url = f"https://www.tradingview.com/api/v1/symbols_list/custom/{watchlist_id}/"
    async with httpx.AsyncClient(timeout=10, headers=_BROWSER_HEADERS) as c:
        r = await c.get(url, cookies=_auth_cookies())
        r.raise_for_status()
        data = r.json()
    return data.get("symbols", []) if isinstance(data, dict) else data


# ---------------------------------------------------------------------------
# 3. Historical OHLCV via tvDatafeed (optional)
# ---------------------------------------------------------------------------

def get_ohlcv(symbol: str, exchange: str = "NASDAQ", interval: str = "1d",
              n_bars: int = 250) -> list[dict]:
    try:
        from tvDatafeed import TvDatafeed, Interval  # type: ignore
    except ImportError:
        raise RuntimeError(
            "tvDatafeed not installed. `pip install --upgrade git+https://github.com/"
            "rongardF/tvdatafeed.git` (the PyPI version is stale)."
        )
    interval_map = {
        "1m": Interval.in_1_minute, "5m": Interval.in_5_minute,
        "15m": Interval.in_15_minute, "30m": Interval.in_30_minute,
        "1h": Interval.in_1_hour, "2h": Interval.in_2_hour,
        "4h": Interval.in_4_hour, "1d": Interval.in_daily,
        "1w": Interval.in_weekly, "1M": Interval.in_monthly,
    }
    if interval not in interval_map:
        raise ValueError(f"interval must be one of {list(interval_map)}")
    tv = TvDatafeed(
        username=os.environ.get("TV_USERNAME"),
        password=os.environ.get("TV_PASSWORD"),
    )
    df = tv.get_hist(symbol=symbol, exchange=exchange,
                     interval=interval_map[interval], n_bars=n_bars)
    if df is None:
        return []
    df = df.reset_index()
    return [
        {
            "datetime": str(row["datetime"]),
            "open": float(row["open"]), "high": float(row["high"]),
            "low": float(row["low"]),   "close": float(row["close"]),
            "volume": float(row["volume"]),
        }
        for _, row in df.iterrows()
    ]
