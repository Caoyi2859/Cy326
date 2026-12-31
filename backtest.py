"""Rolling 7-day backtest of strategy.pick on hourly closes (stdlib only).

Usage: python3 backtest.py <history.json>   # {"BTC": [[ts_ms, close], ...], ...}
Costs: 5 bps per unit of turnover + 0.003%/h funding on gross (conservative
for paper perps). Rebalance check every 6h; 2.5% underlying stop checked
hourly; daily +8% lock cuts gross to 1x for the rest of the UTC day.
Reports every rolling 7-day window's return and MPPM(gamma=10) over its
8 UTC-day splits (first/last partial approximated by calendar splits).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

from strategy import mppm_gamma10, pick

COST = 0.0005
FUNDING_H = 0.00003
STOP = 0.025


def simulate(ts: list[int], series: dict[str, list[float]], start: int,
             hours: int = 168, gross: float = 3.5) -> tuple[float, float]:
    equity = 1.0
    coin = side = None
    entry_price = 0.0
    cooldown_until = -1
    daily: dict[str, float] = {}
    day_anchor: dict[str, float] = {}
    for i in range(start, start + hours):
        day = datetime.fromtimestamp(ts[i] / 1000, timezone.utc).date().isoformat()
        day_anchor.setdefault(day, equity)
        # mark-to-market one hour
        if coin is not None:
            r = series[coin][i] / series[coin][i - 1] - 1.0
            sign = 1 if side == "buy" else -1
            day_gain = equity / day_anchor[day] - 1.0
            g = 1.0 if day_gain >= 0.08 else gross
            equity *= 1.0 + sign * g * r - g * FUNDING_H
            move = series[coin][i] / entry_price - 1.0
            if (-move if side == "buy" else move) >= STOP:
                equity *= 1.0 - g * COST
                coin = side = None
                cooldown_until = i + 2
        daily[day] = equity
        if i % 6 == 0 and i > cooldown_until:
            hist = {c: s[:i + 1] for c, s in series.items()}
            choice = pick(hist)
            new_coin, new_side = (choice[0], choice[1]) if choice else (None, None)
            if (new_coin, new_side) != (coin, side):
                turnover = (gross if coin else 0.0) + (gross if new_coin else 0.0)
                equity *= 1.0 - turnover * COST
                coin, side = new_coin, new_side
                if coin:
                    entry_price = series[coin][i]
    days = sorted(daily)
    prev, rets = 1.0, []
    for d in days:
        rets.append(daily[d] / prev - 1.0)
        prev = daily[d]
    return equity - 1.0, mppm_gamma10(rets)


def main() -> int:
    raw = json.load(open(sys.argv[1]))
    coins = sorted(raw)
    ts = [row[0] for row in raw[coins[0]]]
    series = {c: [row[1] for row in raw[c]] for c in coins}
    n = len(ts)
    for gross in (2.0, 2.5, 3.5):
        results = [simulate(ts, series, s, gross=gross)
                   for s in range(73, n - 168, 24)]
        rets = sorted(r for r, _ in results)
        mppms = sorted(m for _, m in results)
        k = len(results)
        print(f"gross={gross}x windows={k} "
              f"ret median={rets[k//2]:+.1%} p75={rets[3*k//4]:+.1%} "
              f"p90={rets[int(k*0.9)]:+.1%} max={rets[-1]:+.1%} min={rets[0]:+.1%} "
              f"P(ret>=15%)={sum(r>=0.15 for r in rets)/k:.0%} "
              f"P(ret>0)={sum(r>0 for r in rets)/k:.0%} "
              f"MPPM median={mppms[k//2]:.2f} p90={mppms[int(k*0.9)]:.2f}")
    # The live race window so far, entered at the latest bar (signal only).
    hist = {c: s for c, s in series.items()}
    print("current signal:", pick(hist))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
