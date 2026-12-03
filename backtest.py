#!/usr/bin/env python3
"""LongTail Backtester — replay a rule on the 30-day cohort's hourly OHLCV.

Same engine as the browser Strategy Lab (web/index.html). Run it to
reproduce the dashboard numbers from data/cohort.json:

  python3 backtest.py            # canonical strategies, all pools
  python3 backtest.py --no-dead  # same, excluding pools dead today

Model (see SCOPE.md):
  entry  = open of first hourly candle at/after created_at + entry_delay_h,
           skipped if no candle within 24h after the entry target or the
           entry hour's volume < min_first_hour_vol_usd
  exit   = first later candle with high >= entry*(1+TP) -> TP price,
           or low <= entry*(1-SL) -> SL price; else close of first candle
           at/after max_hold_h; else last traded close
  costs  = fee + slippage applied on entry and on exit
  size   = fixed USD per trade, equal-weighted
"""
import argparse
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

CANONICAL = {
    "A — Ape at birth":   dict(entry_delay_h=1,  min_first_hour_vol=100, tp=1.0, sl=0.50, max_hold_h=168),
    "B — Patient dip":    dict(entry_delay_h=24, min_first_hour_vol=100, tp=1.0, sl=0.30, max_hold_h=168),
    "C — Quick flip":     dict(entry_delay_h=1,  min_first_hour_vol=100, tp=0.5, sl=0.25, max_hold_h=48),
    "D — Diamond hands":  dict(entry_delay_h=1,  min_first_hour_vol=100, tp=5.0, sl=0.80, max_hold_h=720),
}

DEFAULTS = dict(fee=0.0025, slippage=0.01, size=100.0)


def run_trade(pool, st, fee, slippage):
    """Replay one pool. Returns trade dict or None (skipped)."""
    created = pool["created_ts"]
    candles = pool["candles"]  # [ts, o, h, l, c, v] ascending
    entry_from = created + st["entry_delay_h"] * 3600
    entry = None
    for c in candles:
        if c[0] < entry_from:
            continue
        if c[0] > created + (st["entry_delay_h"] + 24) * 3600:
            return None  # nothing traded within 24h after the entry target
        entry = c
        break
    if entry is None:
        return None
    if entry[5] < st["min_first_hour_vol"]:
        return None
    entry_px = entry[1] * (1 + fee + slippage)
    exit_ts = None
    exit_px = None
    how = None
    for c in candles:
        if c[0] <= entry[0]:
            continue
        if c[2] >= entry[1] * (1 + st["tp"]):
            exit_px, how = entry[1] * (1 + st["tp"]), "TP"
        elif c[3] <= entry[1] * (1 - st["sl"]):
            exit_px, how = entry[1] * (1 - st["sl"]), "SL"
        elif c[0] >= entry[0] + st["max_hold_h"] * 3600:
            exit_px, how = c[4], "max-hold"
        if exit_px is not None:
            exit_ts = c[0]
            break
    if exit_px is None:
        last = candles[-1]
        exit_px, exit_ts, how = last[4], last[0], "ran out"
    exit_px = exit_px * (1 - fee - slippage)
    ret = exit_px / entry_px - 1
    return {
        "pool": pool["address"].replace("solana_", ""),
        "name": pool["name"],
        "dex": pool["dex"],
        "status": pool["status"],
        "entry_ts": entry[0],
        "exit_ts": exit_ts,
        "how": how,
        "ret": ret,
        "entry_px": entry[1],
        "exit_px": exit_px,
    }


def metrics(trades, size):
    if not trades:
        return {"n": 0}
    rets = sorted(t["ret"] for t in trades)
    wins = sum(1 for r in rets if r > 0)
    pnl = sum(rets) * size
    # equity curve ordered by entry time
    eq = [0.0]
    for t in sorted(trades, key=lambda t: t["entry_ts"]):
        eq.append(eq[-1] + t["ret"] * size)
    peak, mdd = 0.0, 0.0
    for v in eq:
        peak = max(peak, v)
        mdd = min(mdd, v - peak)
    n = len(rets)
    return {
        "n": n,
        "win_rate": wins / n,
        "median_ret": rets[n // 2] if n % 2 == 1 else (rets[n // 2 - 1] + rets[n // 2]) / 2,
        "mean_ret": sum(rets) / n,
        "total_ret": sum(rets),
        "pnl_usd": pnl,
        "max_dd_usd": mdd,
        "best": max(rets),
        "worst": min(rets),
        "exits": {h: sum(1 for t in trades if t["how"] == h) for h in ("TP", "SL", "max-hold", "ran out")},
    }


def run(pools, st, fee, slippage, size, exclude_dead=False):
    use = [p for p in pools if not (exclude_dead and p["status"] == "dead")]
    trades = []
    for p in use:
        t = run_trade(p, st, fee, slippage)
        if t:
            trades.append(t)
    return trades, metrics(trades, size)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-dead", action="store_true", help="exclude pools dead today")
    ap.add_argument("--data", default=os.path.join(ROOT, "data", "cohort.json"))
    ap.add_argument("--dump-results", action="store_true",
                    help="write web/results.json (canonical strategies, both with and without dead pools)")
    args = ap.parse_args()
    with open(args.data) as f:
        data = json.load(f)
    pools = data["pools"]
    print(f"cohort: {data['collected_n']} pools, "
          f"{sum(len(p['candles']) for p in pools)} hourly candles, "
          f"snapshot {data['generated_at_utc']}")
    print(f"fee={DEFAULTS['fee']*100:.2f}% slippage={DEFAULTS['slippage']*100:.0f}% "
          f"each way, size=${DEFAULTS['size']:.0f}/trade"
          + (" | EXCLUDING dead pools" if args.no_dead else " | dead pools INCLUDED"))
    results = []
    for name, st in CANONICAL.items():
        trades, m = run(pools, st, DEFAULTS["fee"], DEFAULTS["slippage"],
                        DEFAULTS["size"], exclude_dead=args.no_dead)
        if not m["n"]:
            print(f"{name}: no trades"); continue
        print(f"{name}: n={m['n']} win={m['win_rate']*100:.1f}% "
              f"median={m['median_ret']*100:+.1f}% mean={m['mean_ret']*100:+.1f}% "
              f"total={m['total_ret']*100:+.1f}% pnl=${m['pnl_usd']:+.0f} "
              f"maxDD=${m['max_dd_usd']:.0f} best={m['best']*100:+.0f}% "
              f"worst={m['worst']*100:+.0f}% exits={m['exits']}")
        results.append({"name": name, "rule": describe(st), "metrics": m})
    if args.dump_results:
        both = []
        for name, st in CANONICAL.items():
            _, m_all = run(pools, st, DEFAULTS["fee"], DEFAULTS["slippage"], DEFAULTS["size"], exclude_dead=False)
            _, m_ex = run(pools, st, DEFAULTS["fee"], DEFAULTS["slippage"], DEFAULTS["size"], exclude_dead=True)
            both.append({"name": name, "rule": describe(st), "metrics": m_all, "metrics_ex_dead": m_ex})
        out = {"generated_at_utc": data["generated_at_utc"],
               "fee": DEFAULTS["fee"], "slippage": DEFAULTS["slippage"], "size": DEFAULTS["size"],
               "canonical": both}
        with open(os.path.join(ROOT, "web", "results.json"), "w") as f:
            json.dump(out, f)
        print("wrote web/results.json")
    return 0


def describe(st):
    return (f"entry +{st['entry_delay_h']}h, entry-hour vol ≥ ${st['min_first_hour_vol']}, "
            f"TP +{st['tp']*100:.0f}%, SL −{st['sl']*100:.0f}%, max hold {st['max_hold_h']}h")


if __name__ == "__main__":
    sys.exit(main())
