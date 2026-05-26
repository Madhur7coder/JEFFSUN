# JeffSUN.AI

A rules engine that encodes Jeff Sun's ([@jfsrev](https://x.com/jfsrev)) publicly
disclosed trading framework and applies it to any TradingView-exported watchlist.

## Why

Jeff Sun publishes a tight, repeatable swing-trading framework — VCP setups, 15
Execution Hard Rules, and a daily Finviz + TradingView + Compression-screener
workflow. This repo turns the public portion of that framework into code you can
run against your own watchlists.

## What it checks

### Setup gates
| ID | Rule |
| --- | --- |
| `SETUP_VCP` | ATR%(10d) < 0.70 × ATR%(30d) — volatility contraction visible |
| `SETUP_50MA` | Price above a **rising** 50-day MA |

### Jeff's 15 Execution Hard Rules (public ones)
| # | Rule | Coded as |
| --- | --- | --- |
| 1 | Don't enter if LoD > 60% ATR | `HR1_LOD_ATR` |
| 2 | Don't enter if >4× ATR extended above 50-MA | `HR2_50MA_EXT` |
| 3 | No single-name biotechs (gap risk) | `HR3_NO_BIOTECH` |
| 4 | Don't enter without substantial RVOL | `HR4_RVOL` (≥ 1.5×) |
| 5–10 | *Not publicly disclosed* | stub, passes by default |
| 11 | More cautious as SPY rises consecutive days | `HR11_MKT_STREAK` (informational) |
| 12 | Add to durable winners (position-mgmt, not a scan filter) | n/a |
| 13 | Caution layering into gap-up opens | `HR13_GAP_UP` |
| 14 | Long only — shorts only via inverse ETFs | `HR14_LONG_ONLY` |
| 15 | *Private to Jeff's X subscribers* | stub |

Sources:
- Substack guide (paywalled): <https://jfsrev.substack.com/p/my-trading-tools-process-routine>
- Public "15 Execution Hard Rules" note: <https://substack.com/@jfsrev/note/c-173423660>
- Tweets: <https://x.com/jfsrev>

## Install

```bash
pip install -r requirements.txt
```

## Use it on your TradingView watchlist

1. In TradingView, open your watchlist → **⋯ menu** → *Export watchlist* → save as `.txt`.
2. Drop it in `watchlists/`.
3. Run:

```bash
python -m jeffsun_ai.cli watchlists/your_list.txt
```

Add `--all` to see every ticker with a rule-by-rule breakdown:

```bash
python -m jeffsun_ai.cli watchlists/your_list.txt --all
```

## Output

The CLI prints a **Focus List** of tickers that pass every hard gate, sorted by
RVOL, with the key metrics inline:

```
=== FOCUS LIST  (3 of 12 qualify) ===
  NVDA   px=  920.13  RVOL=2.10×  50MA-ext=2.40×ATR  VCP=0.55
  ...
```

## Limitations

- Built on `yfinance` daily bars — no live intraday data, so the LoD/ATR check
  uses *today's session range* rather than the live LoD. For real-time signals,
  swap the data source for TradingView's intraday feed or your broker.
- Rules #5–#10 and #15 are not publicly disclosed; they're stubbed and always
  pass. Add your own interpretation in `jeffsun_ai/rules.py` if you've inferred
  them from Jeff's posts.
- Position-management rule #12 isn't a scan filter — applies only to existing
  holdings, not new entries.

## MCP server

This repo also ships a **TradingView MCP server** (`jeffsun_mcp/`) that exposes
the rule engine + TradingView scanner/watchlist/OHLCV access to any MCP client
(Claude Desktop, Claude Code, Cursor). See [`MCP_SETUP.md`](./MCP_SETUP.md).

## Disclaimer

This is a personal study tool, not investment advice. Do your own work.
