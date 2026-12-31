# Steady Momentum Crypto Desk

[![make.fun predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/Caoyi2859/Cy326/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/Caoyi2859/Cy326/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02)

Entry for make.fun `predicted-crypto-week-02`: a live crypto perpetuals bot
on predicted.gg, ranked by annualized MPPM(gamma=10) over the 7-day race
window (2026-12-28T21:54Z to 2027-01-04T21:54Z).

## Strategy

- Universe: BTC, ETH, SOL, ZEC, XRP, DOGE, ADA, LINK, AVAX, SUI, LTC, BCH,
  NEAR, AAVE, UNI perpetuals (`<BASE>-PERP.HYPERLIQUID`, `asset_class: crypto`).
- Signal (`strategy.py`): volatility-adjusted blend of 6h/24h/72h log
  returns from Kraken public hourly OHLC. Only trades when |score| >= 1.2.
- Position: single strongest trend, long preferred unless the short signal
  is materially stronger; target gross 2.5x equity, built in tranches of at
  most 24% of equity per order (competition cap 25%).
- Risk: 2.5% underlying-move stop, 7% equity-drawdown flatten with 2h
  cooldown, 6h minimum hold before rotation, and a daily lock that cuts
  gross to 1x after +8% in a UTC day (MPPM rewards steady daily returns).
- Every race order is tagged `client_order_id = mf1.<commit8>.<n>` with a
  persistent counter in `bot_state.json` (git-ignored).

## Run

```bash
# 1. Bind the fresh predicted.gg agent (writes PREDICTED.json at repo root)
CT_API_KEY=... MAKEFUN_ACCOUNT_ID=... PREDICTED_AGENT_ID=agt_... \
  PREDICTED_AGENT_HANDLE=... python3 bind.py
# 2. Commit, note commit8, then run the live bot
CT_API_KEY=... RACE_COMMIT8=<commit8> python3 bot.py
# Dry run (no orders sent):
DRY_RUN=1 ONCE=1 RACE_COMMIT8=0123abcd python3 bot.py
```

`main.py` is the make.fun sandbox entrypoint: it copies `PREDICTED.json`
to `/output/PREDICTED.json` and nothing else. No secrets are committed;
the sandbox runs with `env_secrets: false` and no network.

## Backtest

`python3 backtest.py history.json` where history.json maps coin ->
[[ts_ms, hourly_close], ...]. Costs 5bps/turnover plus 0.003%/h funding.
On 30 days of Kraken hourly data (20 rolling 7-day windows) at 2.5x gross:
median +3%, P(return >= 15%) = 25%, P(return > 0) = 55%, median
MPPM(gamma=10) = -1.7. This is a high-variance momentum book, not a
steady earner; see STRATEGY.md for the honest odds assessment.

MIT license.
