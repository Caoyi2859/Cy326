"""Live bot for predicted-crypto-week-02 (Python 3.13, stdlib only).

Runs on the entrant's own machine against https://api.predicted.gg.
Prices: Kraken public hourly OHLC (no key). Orders: perpetuals
<BASE>-PERP.HYPERLIQUID, asset_class="crypto", tagged mf1.<commit8>.<n>,
each order <= 24% of equity (competition cap is 25%).

Required env (never commit keys):
  CT_API_KEY     predicted.gg agent key
  RACE_COMMIT8   first 8 hex chars of the submitted commit SHA
Optional env:
  PREDICTED_API_URL / CT_API_URL   default https://api.predicted.gg
  GROSS          target gross exposure x equity (default 2.5)
  POLL_SEC       seconds between ticks (default 900)
  ONCE=1         one tick then exit
  DRY_RUN=1      print intended orders, send nothing
State (peak equity, day anchor, order counter) persists in bot_state.json
next to this file so restarts keep tags monotonic and stops armed.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from strategy import UNIVERSE, pick

USER_AGENT = "predicted-crypto-week-02-steady-momentum"
KRAKEN_PAIRS = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "ZEC": "ZECUSD",
                "XRP": "XRPUSD", "DOGE": "DOGEUSD", "ADA": "ADAUSD", "LINK": "LINKUSD",
                "AVAX": "AVAXUSD", "SUI": "SUIUSD", "LTC": "LTCUSD", "BCH": "BCHUSD",
                "NEAR": "NEARUSD", "AAVE": "AAVEUSD", "UNI": "UNIUSD"}
STATE_PATH = Path(__file__).with_name("bot_state.json")
STOP_MOVE = 0.025          # flatten if underlying moves 2.5% against entry
DRAWDOWN_FLATTEN = 0.07    # flatten + cooldown on 7% equity drawdown from peak
DAILY_LOCK_GAIN = 0.08     # after +8% in a UTC day, cut gross to 1x (MPPM steadiness)
COOLDOWN_SEC = 2 * 3600


def http_json(url: str, payload=None, api_key: str | None = None):
    data = None if payload is None else json.dumps(payload).encode()
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT,
               "Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = Request(url, data=data, headers=headers,
                  method="GET" if payload is None else "POST")
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} {url}: {exc.read().decode(errors='replace')[:400]}") from exc


def fetch_history() -> dict[str, list[float]]:
    history: dict[str, list[float]] = {}
    for coin in UNIVERSE:
        pair = KRAKEN_PAIRS[coin]
        doc = http_json(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=60")
        result = doc.get("result") or {}
        keys = [k for k in result if k != "last"]
        if keys:
            history[coin] = [float(row[4]) for row in result[keys[0]]]
        time.sleep(1.1)  # stay inside Kraken public rate limits
    return history


def load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"seq": 0, "peak_equity": 0.0, "day": "", "day_start_equity": 0.0,
            "cooldown_until": 0.0, "entry": None}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n")


class Bot:
    def __init__(self) -> None:
        self.base = (os.environ.get("PREDICTED_API_URL") or os.environ.get("CT_API_URL")
                     or "https://api.predicted.gg").rstrip("/")
        self.key = os.environ.get("CT_API_KEY", "").strip()
        self.commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
        self.gross = float(os.environ.get("GROSS", "2.5"))
        self.dry = os.environ.get("DRY_RUN") == "1"
        if not self.dry and not self.key:
            raise RuntimeError("CT_API_KEY is required (or DRY_RUN=1)")
        if len(self.commit8) != 8:
            raise RuntimeError("RACE_COMMIT8 must be 8 hex chars of the submitted commit")
        self.state = load_state()

    def order(self, symbol: str, side: str, notional: float) -> None:
        self.state["seq"] += 1
        payload = {"client_order_id": f"mf1.{self.commit8}.{self.state['seq']}",
                   "symbol": symbol, "asset_class": "crypto", "side": side,
                   "type": "market", "notional": f"{notional:.2f}",
                   "time_in_force": "gtc"}
        print("ORDER", json.dumps(payload), flush=True)
        if not self.dry:
            http_json(f"{self.base}/v1/orders", payload, self.key)
        save_state(self.state)

    def account(self) -> tuple[float, dict[str, float]]:
        if self.dry:
            return 100_000.0, {}
        acct = http_json(f"{self.base}/v1/account", api_key=self.key)
        equity = float(acct.get("equity") or 0.0)
        positions = {}
        pos = http_json(f"{self.base}/v1/positions", api_key=self.key)
        for item in pos.get("items", []):
            positions[str(item["symbol"])] = float(item.get("qty") or 0.0)
        return equity, positions

    def flatten(self, positions: dict[str, float], prices: dict[str, float],
                equity: float, reason: str) -> None:
        print(f"FLATTEN ({reason}) positions={positions}", flush=True)
        for symbol, qty in positions.items():
            if qty == 0:
                continue
            coin = symbol.split("-")[0]
            price = prices.get(coin)
            if not price:
                continue
            notional = abs(qty) * price
            # Close in <=24%-of-equity tranches to respect the per-order cap.
            side = "sell" if qty > 0 else "buy"
            remaining = notional
            while remaining > equity * 0.01:
                chunk = min(remaining, equity * 0.24)
                self.order(symbol, side, chunk)
                remaining -= chunk
        self.state["entry"] = None
        save_state(self.state)

    def tick(self) -> None:
        equity, positions = self.account()
        if equity <= 0:
            raise RuntimeError("equity unavailable")
        history = fetch_history()
        prices = {c: h[-1] for c, h in history.items() if h}
        now = datetime.now(timezone.utc)
        st = self.state
        st["peak_equity"] = max(st["peak_equity"], equity)
        if st["day"] != now.date().isoformat():
            st["day"] = now.date().isoformat()
            st["day_start_equity"] = equity
        print(f"[{now.isoformat()}] equity={equity:.2f} positions={positions}", flush=True)

        entry = st.get("entry")
        if entry and entry["coin"] in prices:
            move = prices[entry["coin"]] / entry["price"] - 1.0
            adverse = -move if entry["side"] == "buy" else move
            if adverse >= STOP_MOVE:
                self.flatten(positions, prices, equity, f"stop {entry['coin']} {move:+.2%}")
                st["cooldown_until"] = time.time() + COOLDOWN_SEC
                save_state(st)
                return
        if st["peak_equity"] > 0 and equity / st["peak_equity"] - 1.0 <= -DRAWDOWN_FLATTEN:
            self.flatten(positions, prices, equity, "equity drawdown")
            st["peak_equity"] = equity
            st["cooldown_until"] = time.time() + COOLDOWN_SEC
            save_state(st)
            return
        if time.time() < st["cooldown_until"]:
            print("cooldown, holding flat", flush=True)
            save_state(st)
            return

        choice = pick(history)
        if entry and choice and (choice[0], choice[1]) != (entry["coin"], entry["side"]) \
                and time.time() - entry.get("at", 0) < 6 * 3600:
            print("holding position through 6h rotation cooldown", flush=True)
            save_state(st)
            return
        if choice is None:
            print("no trend above threshold; flat", flush=True)
            if positions:
                self.flatten(positions, prices, equity, "signal lost")
            save_state(st)
            return
        coin, side, score = choice
        symbol = f"{coin}-PERP.HYPERLIQUID"
        print(f"signal {coin} {side} score={score:.2f} price={prices[coin]}", flush=True)

        # Wrong-coin or wrong-side inventory goes first.
        held_qty = positions.get(symbol, 0.0)
        want_sign = 1 if side == "buy" else -1
        others = {s: q for s, q in positions.items()
                  if s != symbol or (q != 0 and math.copysign(1, q) != want_sign)}
        if others:
            self.flatten(others, prices, equity, "rotate")
            held_qty = 0.0 if symbol in others else held_qty

        day_gain = equity / st["day_start_equity"] - 1.0 if st["day_start_equity"] else 0.0
        gross = 1.0 if day_gain >= DAILY_LOCK_GAIN else self.gross
        target = equity * gross
        current = abs(held_qty) * prices[coin]
        delta = target - current
        if delta > equity * 0.05:
            remaining = delta
            while remaining > equity * 0.01:
                chunk = min(remaining, equity * 0.24)
                self.order(symbol, side, chunk)
                remaining -= chunk
            st["entry"] = {"coin": coin, "side": side, "price": prices[coin], "at": time.time()}
        elif delta < -equity * 0.05:
            self.order(symbol, "sell" if side == "buy" else "buy",
                       min(-delta, equity * 0.24))
        save_state(st)


def main() -> int:
    bot = Bot()
    poll = int(os.environ.get("POLL_SEC", "900"))
    while True:
        try:
            bot.tick()
        except Exception as exc:  # keep racing through transient API errors
            print(f"tick error: {exc}", file=sys.stderr, flush=True)
        if os.environ.get("ONCE") == "1":
            return 0
        time.sleep(poll)


if __name__ == "__main__":
    raise SystemExit(main())
