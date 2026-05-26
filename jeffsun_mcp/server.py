"""MCP stdio server — registers tools and dispatches to the TradingView client
and the JeffSUN.AI rule engine."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from . import tradingview as tv
from jeffsun_ai.rules import evaluate

server = Server("jeffsun-tradingview")


# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

@server.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="tv_search",
            description="Search TradingView for symbols matching a query (company name or ticker).",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "limit": {"type": "integer", "default": 20},
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="tv_get_technicals",
            description=(
                "Bulk-fetch technical data (close, volume, ATR, SMA50/200, RVOL, sector, "
                "gap, day high/low) for a list of symbols via TradingView's scanner endpoint. "
                "Pass tickers like 'NVDA' or 'NASDAQ:NVDA'."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "symbols": {"type": "array", "items": {"type": "string"}},
                    "market": {"type": "string", "default": "america",
                                "description": "TV market: america, india, uk, etc."},
                },
                "required": ["symbols"],
            },
        ),
        Tool(
            name="tv_get_ohlcv",
            description=(
                "Fetch historical OHLCV bars for a symbol via tvDatafeed. "
                "Intervals: 1m,5m,15m,30m,1h,2h,4h,1d,1w,1M. Requires tvDatafeed installed; "
                "optional TV_USERNAME/TV_PASSWORD env vars for higher rate limits."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "exchange": {"type": "string", "default": "NASDAQ"},
                    "interval": {"type": "string", "default": "1d"},
                    "n_bars": {"type": "integer", "default": 250},
                },
                "required": ["symbol"],
            },
        ),
        Tool(
            name="tv_list_watchlists",
            description="List your personal TradingView watchlists. Requires TV_SESSIONID env var.",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="tv_get_watchlist",
            description="Fetch the symbols in one of your TradingView watchlists by ID. Requires TV_SESSIONID.",
            inputSchema={
                "type": "object",
                "properties": {"watchlist_id": {"type": ["integer", "string"]}},
                "required": ["watchlist_id"],
            },
        ),
        Tool(
            name="jeffsun_screen",
            description=(
                "Run the JeffSUN.AI rule engine (Jeff Sun's public trading rules) against a list "
                "of symbols. Returns each ticker's pass/fail per rule plus the focus-list verdict. "
                "Uses TradingView scanner data for metrics."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "symbols": {"type": "array", "items": {"type": "string"}},
                    "market": {"type": "string", "default": "america"},
                },
                "required": ["symbols"],
            },
        ),
    ]


# ---------------------------------------------------------------------------
# Tool dispatch
# ---------------------------------------------------------------------------

@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    try:
        if name == "tv_search":
            data = await tv.search_symbols(arguments["query"], arguments.get("limit", 20))
        elif name == "tv_get_technicals":
            data = await tv.get_technicals(arguments["symbols"], arguments.get("market", "america"))
        elif name == "tv_get_ohlcv":
            data = tv.get_ohlcv(
                arguments["symbol"],
                arguments.get("exchange", "NASDAQ"),
                arguments.get("interval", "1d"),
                arguments.get("n_bars", 250),
            )
        elif name == "tv_list_watchlists":
            data = await tv.list_watchlists()
        elif name == "tv_get_watchlist":
            data = await tv.get_watchlist(arguments["watchlist_id"])
        elif name == "jeffsun_screen":
            data = await _jeffsun_screen(arguments["symbols"], arguments.get("market", "america"))
        else:
            return [TextContent(type="text", text=f"Unknown tool: {name}")]
    except Exception as e:
        return [TextContent(type="text", text=f"ERROR in {name}: {e}")]
    return [TextContent(type="text", text=json.dumps(data, indent=2, default=str))]


# ---------------------------------------------------------------------------
# JeffSUN.AI integration — translate TV scanner data → rule-engine metrics
# ---------------------------------------------------------------------------

async def _jeffsun_screen(symbols: list[str], market: str) -> dict:
    rows = await tv.get_technicals(symbols, market)
    reports = []
    for row in rows:
        sym = (row.get("symbol") or "").split(":")[-1]
        close = row.get("close")
        atr = row.get("ATR")
        sma50 = row.get("SMA50")
        sma200 = row.get("SMA200")
        rvol = row.get("relative_volume_10d_calc")
        gap = row.get("gap")
        high_d, low_d = row.get("High.D"), row.get("Low.D")
        today_range = (high_d - low_d) if (high_d is not None and low_d is not None) else None

        metrics = {
            "symbol": sym,
            "price": close,
            "today_range": today_range,
            "gap_pct": (gap / 100.0) if gap is not None else None,
            "atr14": atr,
            # Scanner doesn't give ATR%(10) vs ATR%(30) directly — proxy with
            # SMA200 vs SMA50 slope as a "trend tightness" approximation when
            # ATR ratios aren't available. Set both equal so SETUP_VCP is
            # neutral when we lack the data.
            "atr_pct_10": (atr / close) if (atr and close) else None,
            "atr_pct_30": (atr / close) if (atr and close) else None,
            "ma50": sma50,
            "ma50_slope_20d": ((sma50 - sma200) / sma200) if (sma50 and sma200) else 0.0,
            "rvol": rvol,
            "sector": row.get("sector"),
            "industry": row.get("industry"),
            "spy_up_streak": 0,
            "bias": "long",
        }
        results, qualifies = evaluate(metrics)
        reports.append({
            "symbol": sym,
            "qualifies": qualifies,
            "metrics": metrics,
            "rules": [
                {"id": r.rule_id, "name": r.name, "passed": r.passed, "detail": r.detail}
                for r in results
            ],
        })
    focus = [r["symbol"] for r in reports if r["qualifies"]]
    return {"focus_list": focus, "reports": reports}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def _run() -> None:
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
