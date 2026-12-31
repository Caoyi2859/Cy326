"""Momentum selection shared by the live bot and the backtest (stdlib only).

Score = vol-adjusted blend of 6h / 24h / 72h log returns. The bot holds a
single concentrated perpetual position (long the strongest coin, or short the
weakest when the downtrend is clearly stronger), because a late entrant in a
7-day MPPM race cannot catch a +15% top-50 threshold with a diversified
low-gross book. Risk is bounded by gross cap, per-order tranche cap, an
underlying-move stop, an equity drawdown flatten, and a daily profit lock.
"""
from __future__ import annotations

import math
import statistics

UNIVERSE = ["BTC", "ETH", "SOL", "ZEC", "XRP", "DOGE", "ADA", "LINK",
            "AVAX", "SUI", "LTC", "BCH", "NEAR", "AAVE", "UNI"]


def momentum_score(closes: list[float]) -> float | None:
    """Vol-adjusted momentum; needs >= 73 hourly closes."""
    if len(closes) < 73 or any(c <= 0 for c in closes[-73:]):
        return None
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(len(closes) - 72, len(closes))]
    vol = statistics.pstdev(rets) or 1e-9
    r6 = math.log(closes[-1] / closes[-7])
    r24 = math.log(closes[-1] / closes[-25])
    r72 = math.log(closes[-1] / closes[-73])
    # Weight recent trend most; scale by hourly vol so a wild coin does not
    # win on noise alone.
    return (0.45 * r6 / math.sqrt(6) + 0.35 * r24 / math.sqrt(24)
            + 0.20 * r72 / math.sqrt(72)) / vol


def pick(history: dict[str, list[float]], min_abs_score: float = 1.2):
    """Return (coin, side, score) for the strongest trend, or None to stay flat."""
    scored = []
    for coin, closes in history.items():
        s = momentum_score(closes)
        if s is not None:
            scored.append((s, coin))
    if not scored:
        return None
    scored.sort()
    weakest, strongest = scored[0], scored[-1]
    # Prefer the long side unless the short signal is materially stronger:
    # crypto upside tails are fatter and funding usually penalises shorts less
    # reliably than momentum continuation rewards longs in a broad rally.
    if strongest[0] >= min_abs_score and strongest[0] >= -weakest[0] * 0.85:
        return strongest[1], "buy", strongest[0]
    if weakest[0] <= -min_abs_score:
        return weakest[1], "sell", weakest[0]
    return None


def mppm_gamma10(daily_returns: list[float]) -> float:
    """Annualized MPPM(gamma=10), 365 periods/year, rf=0 (official formula)."""
    gamma = 10.0
    t = len(daily_returns)
    if t == 0:
        return 0.0
    if any(1.0 + r <= 0 for r in daily_returns):
        return -100.0
    mean_g = sum((1.0 + r) ** (1.0 - gamma) for r in daily_returns) / t
    return (365.0 / (1.0 - gamma)) * math.log(mean_g)
