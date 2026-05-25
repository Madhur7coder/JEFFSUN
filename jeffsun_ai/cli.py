"""JeffSUN.AI CLI — run a TradingView-exported watchlist through Jeff Sun's rules.

Usage:
    python -m jeffsun_ai.cli watchlists/my_list.txt
    python -m jeffsun_ai.cli watchlists/my_list.txt --all   # show every ticker
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .screener import screen_watchlist


def _load(path: Path) -> list[str]:
    raw = path.read_text()
    # TradingView .txt export uses commas and/or newlines, may contain section
    # headers prefixed with "###".
    tokens: list[str] = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("###"):
            continue
        tokens.extend(t for t in line.split(",") if t.strip())
    return tokens


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="jeffsun_ai")
    p.add_argument("watchlist", type=Path, help="Path to a TradingView watchlist export (.txt)")
    p.add_argument("--all", action="store_true", help="Show every ticker, not just qualifiers")
    args = p.parse_args(argv)

    if not args.watchlist.exists():
        print(f"Watchlist not found: {args.watchlist}", file=sys.stderr)
        return 2

    symbols = _load(args.watchlist)
    print(f"Loaded {len(symbols)} symbols from {args.watchlist}")
    print("Fetching data and running JeffSUN.AI rules…\n")

    reports = screen_watchlist(symbols)
    focus = [r for r in reports if r.qualifies]
    focus.sort(key=lambda r: r.metrics.get("rvol") or 0, reverse=True)

    print(f"=== FOCUS LIST  ({len(focus)} of {len(reports)} qualify) ===")
    for r in focus:
        m = r.metrics
        print(
            f"  {r.symbol:6}  px={m['price']:>8.2f}  "
            f"RVOL={m.get('rvol') or 0:>4.2f}×  "
            f"50MA-ext={(m['price']-m['ma50'])/(m['atr14'] or 1):>4.2f}×ATR  "
            f"VCP={m['atr_pct_10']/(m['atr_pct_30'] or 1):.2f}"
        )

    if args.all:
        print("\n=== ALL TICKERS (rule-by-rule) ===")
        for r in reports:
            tag = "✓" if r.qualifies else "✗"
            print(f"\n{tag} {r.symbol}")
            for res in r.results:
                mark = "✓" if res.passed else "✗"
                print(f"    {mark} [{res.rule_id}] {res.name} — {res.detail}")

    if not focus:
        print("\nNo tickers pass every hard gate today. Try --all to see why.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
