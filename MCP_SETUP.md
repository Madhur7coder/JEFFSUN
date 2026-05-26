# JeffSUN TradingView MCP Server — Setup

A local stdio MCP server that exposes TradingView data + the JeffSUN.AI rule
engine to any MCP client (Claude Desktop, Claude Code, Cursor, etc).

## What you get

| Tool | What it does | Auth needed |
| --- | --- | --- |
| `tv_search` | Symbol search by name/ticker | No |
| `tv_get_technicals` | Bulk technicals (close, ATR, SMA50/200, RVOL, gap, sector) via TradingView's scanner endpoint | No |
| `tv_get_ohlcv` | Historical bars at any timeframe (1m → 1M) via tvDatafeed | Optional (TV login improves limits) |
| `tv_list_watchlists` | Your personal watchlists | `TV_SESSIONID` |
| `tv_get_watchlist` | Symbols in a watchlist by ID | `TV_SESSIONID` |
| `jeffsun_screen` | Runs JeffSUN.AI rule engine over TV scanner data | No |

## 1. Install

```bash
git clone <this repo>
cd JEFFSUN
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e .
# Optional, for tv_get_ohlcv:
pip install --upgrade git+https://github.com/rongardF/tvdatafeed.git
```

The `pip install -e .` step installs the `jeffsun-mcp` entry point.

## 2. Get your TradingView sessionid (for watchlist tools)

1. Log into [tradingview.com](https://www.tradingview.com) in your browser.
2. Open DevTools → Application → Cookies → `https://www.tradingview.com`.
3. Copy the value of `sessionid`. (Optional: also copy `device_t`.)
4. Export it:
   ```bash
   export TV_SESSIONID="<paste-here>"
   export TV_DEVICE_T="<paste-here>"   # optional
   ```

> **Heads-up:** scraping personal data via session cookie is unofficial and
> arguably against TradingView's ToS. Use only on your own account, at your
> own risk. The server stores nothing — the cookie is read from env on each call.

## 3. Register the server with Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS)
or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "jeffsun-tv": {
      "command": "/absolute/path/to/JEFFSUN/.venv/bin/jeffsun-mcp",
      "env": {
        "TV_SESSIONID": "your-sessionid-here",
        "TV_USERNAME": "optional-tv-username",
        "TV_PASSWORD": "optional-tv-password"
      }
    }
  }
}
```

Restart Claude Desktop. The 🔌 icon in the input area should show `jeffsun-tv`
with 6 tools.

## 4. Register with Claude Code CLI

```bash
claude mcp add jeffsun-tv \
  --command /absolute/path/to/JEFFSUN/.venv/bin/jeffsun-mcp \
  --env TV_SESSIONID=your-sessionid-here
```

## 5. Use it

In any chat:

> *"List my TradingView watchlists."*
> → calls `tv_list_watchlists`

> *"Screen watchlist #1234567 through the JeffSUN.AI rules."*
> → calls `tv_get_watchlist` then `jeffsun_screen`

> *"Pull 1-hour bars for NVDA, last 200, and tell me if it's in a VCP."*
> → calls `tv_get_ohlcv` then analyzes locally

## Troubleshooting

- **`TV_SESSIONID not set`** — Export the env var, or set it in the MCP config's
  `env` block, then restart your MCP client.
- **`tvDatafeed not installed`** — `pip install --upgrade git+https://github.com/rongardF/tvdatafeed.git`.
- **403 from scanner endpoint** — Some networks/cloud IPs are blocked by TV.
  Run the server from your local machine (residential IP), not a VPS.
- **Watchlist endpoint returns empty / 401** — Your `sessionid` expired. Log
  into TradingView in your browser and copy a fresh cookie.
