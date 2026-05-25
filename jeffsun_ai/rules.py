"""Codified rules from Jeff Sun's public trading framework.

Each rule is a pure function: (metrics: dict) -> RuleResult
where `metrics` carries the per-ticker market data computed in screener.py.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class RuleResult:
    rule_id: str
    name: str
    passed: bool
    detail: str


# ---------------------------------------------------------------------------
# Setup rules — what makes something "stalkable" before it moves
# ---------------------------------------------------------------------------

def setup_vcp_compression(m: dict) -> RuleResult:
    """VCP (Volatility Contraction Pattern): recent ATR% must contract vs prior window.

    Jeff: "Every sustainable price expansion rally will always be preceded by a
    phase of price contraction/tightening." A watchlist stock is only upgraded
    to the focus list when some form of VCP is visible in price (or price+vol).
    Proxy: ATR%(last 10d) < 0.7 * ATR%(prior 30d).
    """
    a10 = m.get("atr_pct_10")
    a30 = m.get("atr_pct_30")
    if a10 is None or a30 is None or a30 == 0:
        return RuleResult("SETUP_VCP", "VCP contraction", False, "insufficient data")
    ratio = a10 / a30
    ok = ratio < 0.70
    return RuleResult(
        "SETUP_VCP", "VCP contraction",
        ok, f"ATR10/ATR30 = {ratio:.2f} ({'tight' if ok else 'not contracted'})"
    )


def setup_above_50ma(m: dict) -> RuleResult:
    """Trade only from constructive structure: price above rising 50-MA."""
    px = m.get("price")
    ma50 = m.get("ma50")
    ma50_slope = m.get("ma50_slope_20d")  # %/20d
    if px is None or ma50 is None:
        return RuleResult("SETUP_50MA", "Above rising 50-MA", False, "insufficient data")
    ok = px > ma50 and (ma50_slope or 0) > 0
    return RuleResult(
        "SETUP_50MA", "Above rising 50-MA",
        ok, f"px {px:.2f} vs 50MA {ma50:.2f}, slope_20d {ma50_slope:+.2%}"
    )


# ---------------------------------------------------------------------------
# Jeff's 15 Execution Hard Rules — the publicly disclosed ones
# ---------------------------------------------------------------------------

def hard_rule_1_lod_atr(m: dict) -> RuleResult:
    """#1: Do NOT enter if Low-of-Day already exceeds 60% of daily ATR.

    Interpretation for end-of-day scan: today's range (high-low) must not have
    already consumed >60% of ATR(14) — otherwise the spring is uncoiled.
    """
    rng = m.get("today_range")
    atr = m.get("atr14")
    if rng is None or atr is None or atr == 0:
        return RuleResult("HR1_LOD_ATR", "LoD ≤ 60% ATR", False, "insufficient data")
    consumed = rng / atr
    ok = consumed <= 0.60
    return RuleResult(
        "HR1_LOD_ATR", "LoD ≤ 60% ATR",
        ok, f"today range = {consumed:.0%} of ATR(14)"
    )


def hard_rule_2_extension_from_50ma(m: dict) -> RuleResult:
    """#2: Do NOT enter if price extension from 50-MA exceeds 4× ATR multiples."""
    px = m.get("price")
    ma50 = m.get("ma50")
    atr = m.get("atr14")
    if not all([px, ma50, atr]):
        return RuleResult("HR2_50MA_EXT", "≤ 4× ATR above 50-MA", False, "insufficient data")
    mult = (px - ma50) / atr
    ok = mult <= 4.0
    return RuleResult(
        "HR2_50MA_EXT", "≤ 4× ATR above 50-MA",
        ok, f"extension = {mult:.2f}× ATR"
    )


def hard_rule_3_no_biotechs(m: dict) -> RuleResult:
    """#3: Biotechs excluded from EOD/post-market scan (gap risk).
    Exposure only via IBB/XBI through LABD/LABU.
    """
    sector = (m.get("sector") or "").lower()
    industry = (m.get("industry") or "").lower()
    is_biotech = "biotech" in sector or "biotech" in industry
    ok = not is_biotech
    return RuleResult(
        "HR3_NO_BIOTECH", "Not a single-name biotech",
        ok, f"sector={m.get('sector')}, industry={m.get('industry')}"
    )


def hard_rule_4_rvol(m: dict) -> RuleResult:
    """#4: Do NOT enter if no substantial RVOL.
    Price always fades outside of RVOL. Threshold: RVOL ≥ 1.5×.
    (Jeff cites 40% RVOL at 10min intraday as confirming — but for EOD we
    use day-volume / 20d-avg-volume ≥ 1.5.)
    """
    rvol = m.get("rvol")
    if rvol is None:
        return RuleResult("HR4_RVOL", "RVOL ≥ 1.5×", False, "insufficient data")
    ok = rvol >= 1.5
    return RuleResult("HR4_RVOL", "RVOL ≥ 1.5×", ok, f"RVOL = {rvol:.2f}×")


def hard_rule_11_market_consecutive_up(m: dict) -> RuleResult:
    """#11: Be more cautious as market rises over consecutive days.
    Scored at portfolio level, not per-ticker; surfaced as informational.
    """
    spy_up_streak = m.get("spy_up_streak", 0)
    ok = spy_up_streak < 4
    return RuleResult(
        "HR11_MKT_STREAK", "SPY up-streak < 4d",
        ok, f"SPY consecutive up days = {spy_up_streak}"
    )


def hard_rule_13_gap_up_caution(m: dict) -> RuleResult:
    """#13: Extreme caution layering risk into a gap-up open."""
    gap = m.get("gap_pct")
    if gap is None:
        return RuleResult("HR13_GAP_UP", "No extreme gap up", True, "no premarket data")
    ok = gap < 0.03
    return RuleResult("HR13_GAP_UP", "Gap up < 3%", ok, f"gap = {gap:+.1%}")


def hard_rule_14_long_only(m: dict) -> RuleResult:
    """#14: Always 'long' ideas; short ideas only via inverse ETFs.
    Per-ticker check: if user tagged a short bias, the symbol must be an
    inverse ETF (SQQQ, LABD, SOXS, etc.).
    """
    bias = (m.get("bias") or "long").lower()
    sym = (m.get("symbol") or "").upper()
    inverse_etfs = {"SQQQ", "SPXS", "SDOW", "LABD", "SOXS", "TZA", "SARK", "PSQ", "SH"}
    if bias == "long":
        return RuleResult("HR14_LONG_ONLY", "Long-only or inverse ETF", True, "long bias")
    ok = sym in inverse_etfs
    return RuleResult(
        "HR14_LONG_ONLY", "Long-only or inverse ETF",
        ok, f"short bias on {sym} ({'inverse ETF' if ok else 'NOT inverse ETF'})"
    )


# Rules 5–10 and 15: not publicly disclosed in Jeff's notes.
# Documented as stubs so the framework is auditable.
def hard_rule_undisclosed(num: int) -> Callable:
    def _stub(m: dict) -> RuleResult:
        return RuleResult(
            f"HR{num}_UNDISCLOSED",
            f"Hard rule #{num} (not public)",
            True,
            "rule not disclosed publicly — passes by default",
        )
    return _stub


RULES: list[Callable[[dict], RuleResult]] = [
    setup_vcp_compression,
    setup_above_50ma,
    hard_rule_1_lod_atr,
    hard_rule_2_extension_from_50ma,
    hard_rule_3_no_biotechs,
    hard_rule_4_rvol,
    hard_rule_undisclosed(5),
    hard_rule_undisclosed(6),
    hard_rule_undisclosed(7),
    hard_rule_undisclosed(8),
    hard_rule_undisclosed(9),
    hard_rule_undisclosed(10),
    hard_rule_11_market_consecutive_up,
    # #12 is a position-management rule (add to durable winners) — not a scan filter
    hard_rule_13_gap_up_caution,
    hard_rule_14_long_only,
    hard_rule_undisclosed(15),
]

# Rules that must pass for a ticker to qualify as "focus list" actionable.
HARD_GATES = {
    "SETUP_VCP", "SETUP_50MA",
    "HR1_LOD_ATR", "HR2_50MA_EXT", "HR3_NO_BIOTECH", "HR4_RVOL",
    "HR13_GAP_UP", "HR14_LONG_ONLY",
}


def evaluate(metrics: dict) -> tuple[list[RuleResult], bool]:
    """Run every rule and return (results, is_focus_list_candidate)."""
    results = [r(metrics) for r in RULES]
    qualifies = all(r.passed for r in results if r.rule_id in HARD_GATES)
    return results, qualifies
