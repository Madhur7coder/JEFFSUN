"""Pulls market data and runs each ticker through the rule engine."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Iterable

try:
    import yfinance as yf
    import pandas as pd
except ImportError as e:
    print(f"Missing dependency: {e}. Run: pip install -r requirements.txt", file=sys.stderr)
    raise

from .rules import RuleResult, evaluate


@dataclass
class TickerReport:
    symbol: str
    qualifies: bool
    metrics: dict
    results: list[RuleResult]


def _atr_pct(df: "pd.DataFrame", window: int) -> float | None:
    if len(df) < window + 1:
        return None
    high, low, close = df["High"], df["Low"], df["Close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [(high - low), (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    atr = tr.rolling(window).mean().iloc[-1]
    return float(atr / close.iloc[-1])


def _atr_abs(df: "pd.DataFrame", window: int = 14) -> float | None:
    if len(df) < window + 1:
        return None
    high, low, close = df["High"], df["Low"], df["Close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [(high - low), (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return float(tr.rolling(window).mean().iloc[-1])


def _compute_metrics(symbol: str, spy_up_streak: int = 0, bias: str = "long") -> dict | None:
    try:
        tk = yf.Ticker(symbol)
        df = tk.history(period="6mo", interval="1d", auto_adjust=False)
        if df.empty or len(df) < 60:
            return None
        info = {}
        try:
            info = tk.info or {}
        except Exception:
            pass
        last = df.iloc[-1]
        prev = df.iloc[-2]
        ma50 = float(df["Close"].rolling(50).mean().iloc[-1])
        ma50_20d_ago = float(df["Close"].rolling(50).mean().iloc[-21]) if len(df) > 70 else ma50
        vol20 = float(df["Volume"].rolling(20).mean().iloc[-1])
        return {
            "symbol": symbol,
            "price": float(last["Close"]),
            "today_range": float(last["High"] - last["Low"]),
            "gap_pct": float((last["Open"] - prev["Close"]) / prev["Close"]),
            "atr14": _atr_abs(df, 14),
            "atr_pct_10": _atr_pct(df, 10),
            "atr_pct_30": _atr_pct(df, 30),
            "ma50": ma50,
            "ma50_slope_20d": (ma50 - ma50_20d_ago) / ma50_20d_ago if ma50_20d_ago else 0.0,
            "rvol": float(last["Volume"] / vol20) if vol20 else None,
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "spy_up_streak": spy_up_streak,
            "bias": bias,
        }
    except Exception as e:
        print(f"  ! {symbol}: data fetch failed ({e})", file=sys.stderr)
        return None


def _spy_up_streak() -> int:
    try:
        spy = yf.Ticker("SPY").history(period="1mo", interval="1d")
        closes = spy["Close"]
        streak = 0
        for i in range(len(closes) - 1, 0, -1):
            if closes.iloc[i] > closes.iloc[i - 1]:
                streak += 1
            else:
                break
        return streak
    except Exception:
        return 0


def screen_watchlist(symbols: Iterable[str]) -> list[TickerReport]:
    streak = _spy_up_streak()
    reports: list[TickerReport] = []
    for sym in symbols:
        sym = sym.strip().upper()
        if not sym or sym.startswith("#") or sym.startswith("//"):
            continue
        # TradingView format like "NASDAQ:NVDA" → strip exchange prefix
        if ":" in sym:
            sym = sym.split(":", 1)[1]
        metrics = _compute_metrics(sym, spy_up_streak=streak)
        if metrics is None:
            continue
        results, qualifies = evaluate(metrics)
        reports.append(TickerReport(sym, qualifies, metrics, results))
    return reports
