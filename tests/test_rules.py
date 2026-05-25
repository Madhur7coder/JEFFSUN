"""Smoke tests for the rule engine — no network calls."""
from jeffsun_ai.rules import evaluate, HARD_GATES


def _good_metrics() -> dict:
    return {
        "symbol": "TEST",
        "price": 100.0,
        "today_range": 1.0,          # 50% of ATR
        "gap_pct": 0.005,
        "atr14": 2.0,
        "atr_pct_10": 0.012,         # tight
        "atr_pct_30": 0.025,
        "ma50": 95.0,                # 2.5× ATR extension
        "ma50_slope_20d": 0.04,
        "rvol": 2.1,
        "sector": "Technology",
        "industry": "Semiconductors",
        "spy_up_streak": 1,
        "bias": "long",
    }


def test_clean_setup_qualifies():
    results, ok = evaluate(_good_metrics())
    assert ok, [r for r in results if not r.passed and r.rule_id in HARD_GATES]


def test_biotech_blocked():
    m = _good_metrics()
    m["industry"] = "Biotechnology"
    _, ok = evaluate(m)
    assert not ok


def test_extended_above_50ma_blocked():
    m = _good_metrics()
    m["price"] = 110.0  # 7.5× ATR over 50-MA
    _, ok = evaluate(m)
    assert not ok


def test_low_rvol_blocked():
    m = _good_metrics()
    m["rvol"] = 0.8
    _, ok = evaluate(m)
    assert not ok


def test_gap_up_blocked():
    m = _good_metrics()
    m["gap_pct"] = 0.06
    _, ok = evaluate(m)
    assert not ok


def test_short_on_non_inverse_etf_blocked():
    m = _good_metrics()
    m["bias"] = "short"
    m["symbol"] = "NVDA"
    _, ok = evaluate(m)
    assert not ok


def test_short_on_inverse_etf_allowed():
    m = _good_metrics()
    m["bias"] = "short"
    m["symbol"] = "LABD"
    _, ok = evaluate(m)
    assert ok
