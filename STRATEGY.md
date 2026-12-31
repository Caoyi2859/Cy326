# Honest assessment (2026-12-31, race day 3)

Verified from the live competition API and leaderboard on 2026-12-31:

- Window 2026-12-28T21:54Z -> 2027-01-04T21:54Z. Joining on day 3 means
  ~3 of the 8 UTC-day splits score as flat days; the scoring window is the
  same for everyone.
- 1,954 submissions, 1,543 ranked entries, 875 with MPPM > 0.
- Rank 1: MPPM 41.6, +97.9% in 2.5 days. Rank 50: MPPM 10.9, +14.7%.
  Rank 100: MPPM 5.96. Top-50 median fills: 121.
- To match today's rank-50 MPPM from a standing start needs roughly
  +5% equity per day, steadily, for the remaining ~4.5 days
  (+24.6% total). Incumbents keep trading meanwhile, so the bar rises.
- Backtest (20 rolling 7-day windows, 30d Kraken hourly, costs included):
  at 2.5x gross median +3%, P(>=15%) 25%, median MPPM -1.7. The current
  regime is a broad rally (most coins +4-6% in 6h, ZEC/NEAR +23-24% since
  race start), which is exactly the regime this momentum book needs, but
  sustaining +2%/day underlying for 4 days is a tail outcome.

Estimated chance of a paid top-50 place: roughly 3-5%. Entry is free and
paper-traded, so the expected value is still positive; treat it as a free
lottery ticket with a real strategy attached, not as income.

Hard gates checklist: fresh agent (created >= 2026-12-26T18:30Z,
pre_window_fills = 0), claimed by the owner's GitHub profile (picture +
bio), bot display name + custom avatar + bio set, PREDICTED.json bind
receipt, >= 10 window fills, >= 80% orders tagged mf1.<commit8>.<n>,
crypto fills only, no liquidation (floor score -100).
