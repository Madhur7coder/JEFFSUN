"""JeffSUN MCP server — exposes TradingView data + the JeffSUN.AI rule engine
to any MCP client (Claude Desktop, Claude Code, etc).

Tools exposed:
  - tv_search(query)                          → symbol search
  - tv_get_technicals(symbols, market?)       → bulk technicals (scanner endpoint)
  - tv_get_ohlcv(symbol, interval, n_bars)    → historical bars (tvDatafeed)
  - tv_list_watchlists()                      → your personal watchlists
  - tv_get_watchlist(watchlist_id)            → symbols in a watchlist
  - jeffsun_screen(symbols)                   → run the JeffSUN.AI rules
"""
from .server import main

__all__ = ["main"]
