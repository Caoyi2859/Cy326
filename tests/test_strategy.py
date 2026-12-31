import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from strategy import momentum_score, mppm_gamma10, pick


def series(start, step, n=100):
    return [start * (1 + step) ** i for i in range(n)]


def test_uptrend_scores_positive():
    assert momentum_score(series(100, 0.01)) > 0


def test_downtrend_scores_negative():
    assert momentum_score(series(100, -0.01)) < 0


def test_short_history_is_none():
    assert momentum_score([1.0] * 10) is None


def test_pick_strongest_long():
    hist = {"BTC": series(100, 0.002), "ETH": series(100, 0.01)}
    coin, side, _ = pick(hist)
    assert (coin, side) == ("ETH", "buy")


def test_pick_flat_market_stays_out():
    hist = {"BTC": series(100, 0.0), "ETH": series(100, 0.0)}
    assert pick(hist) is None


def test_mppm_flat_is_zero():
    assert abs(mppm_gamma10([0.0] * 8)) < 1e-9


def test_mppm_steady_gain_positive_and_ruin_floor():
    assert mppm_gamma10([0.01] * 8) > 0
    assert mppm_gamma10([-1.0] + [0.0] * 7) == -100.0


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
