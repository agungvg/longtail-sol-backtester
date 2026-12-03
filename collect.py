#!/usr/bin/env python3
"""Collect hourly OHLCV for the 30-day cohort (pools created 2026-11-03).

Cohort intake: the Survival Study's day-30 megafilter sample (n=499, one
24h window, 720-744h before 2026-12-03T15:00Z). Reused as-is — the intake
is fixed historical data, so re-fetching the same window adds nothing.

Per pool: GET /onchain/networks/solana/pools/{pool}/ohlcv/hour
(aggregate=1, limit=1000, currency=usd). One call per pool.

Outputs:
  data/cohort.json  — full precision, for backtest.py
  web/backtest.json — compact (absolute unix timestamps, 6-sig-fig prices,
                      4-sig-fig volumes), for the browser Strategy Lab.
                      Same engine as backtest.py; the compact rounding can
                      move a trade only if a price sits within ~1e-6 of a
                      TP/SL boundary.

Auth: CoinGecko Pro key via the custom.coingecko connector surrogate.
Never in this file, in args, or in logs.
"""
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "/home/hatch/workspace/custom-connectors/custom.coingecko/bin")
from coingecko import call

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = "/home/hatch/workspace/hackenproof/long-tail/survival-study/data/cohorts.json"


def sig(x, n=4):
    """Round to n significant figures; 0 stays 0."""
    if x == 0 or x is None:
        return 0
    return float(f"{x:.{n}g}")


def fetch_ohlcv(addr, tries=3):
    for i in range(tries):
        try:
            r = call(f"/onchain/networks/solana/pools/{addr}/ohlcv/hour",
                     {"aggregate": 1, "limit": 1000, "currency": "usd"})
            return r["data"]["attributes"]["ohlcv_list"]
        except Exception as e:
            msg = str(e)
            retryable = ("429", "500", "502", "503", "504", "timed out",
                         "Remote end closed", "Connection reset", "URLError", "EOF")
            if i < tries - 1 and any(s in msg for s in retryable):
                time.sleep(2 ** (i + 1))
                continue
            raise


def status(reserve, txns24):
    if reserve >= 1000 and txns24 >= 1:
        return "alive"
    if reserve < 100:
        return "dead"
    return "weak"


def main():
    with open(SRC) as f:
        src = json.load(f)
    cohort30 = [c for c in src["cohorts"] if c["cohort"] == "30d"][0]
    pools = cohort30["pools"]
    print(f"intake: {len(pools)} pools from {cohort30['label']} window "
          f"{cohort30['age_hours']}h before {src['generated_at_utc']}")

    out = []
    failed = []
    t0 = time.time()
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    ckpt_path = os.path.join(ROOT, "data", "checkpoint.json")
    done_addrs = set()
    if os.path.exists(ckpt_path):
        try:
            with open(ckpt_path) as f:
                ckpt = json.load(f)
            out = ckpt.get("pools", [])
            failed = ckpt.get("failed", [])
            done_addrs = {p["address"] for p in out} | {f["address"] for f in failed}
            print(f"resumed from checkpoint: {len(out)} collected, {len(failed)} failed", flush=True)
        except Exception as e:
            print(f"checkpoint unreadable ({e}), starting fresh", flush=True)

    def save_ckpt():
        tmp = ckpt_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"pools": out, "failed": failed}, f)
        os.replace(tmp, ckpt_path)

    def collect_one(item):
        i, p = item
        addr = p["address"].replace("solana_", "")
        import calendar
        created = calendar.timegm(time.strptime(p["pool_created_at"], "%Y-%m-%dT%H:%M:%SZ"))
        try:
            raw = fetch_ohlcv(addr)
        except Exception as e:
            return ("fail", {"address": p["address"], "error": str(e)[:120]})
        candles = sorted(raw, key=lambda c: c[0])
        reserve = float(p["reserve_in_usd"] or 0)
        txns = ((p.get("txns_h24") or {}).get("buys") or 0) + ((p.get("txns_h24") or {}).get("sells") or 0)
        return ("ok", {
            "address": p["address"],
            "name": p["name"],
            "dex": p.get("dex_name") or p.get("dex"),
            "created_at": p["pool_created_at"],
            "created_ts": created,
            "reserve_usd": reserve,
            "status": status(reserve, txns),
            "candles": [[int(c[0]), float(c[1]), float(c[2]), float(c[3]), float(c[4]), float(c[5])] for c in candles],
        })

    # 3-way concurrency: the Analyst plan allows 500 RPM, but the egress
    # proxy drops connections under heavier parallelism. Sequential calls
    # take ~4.5s each; 3 workers lands the run in ~12 min.
    # Resumable: pools already in data/checkpoint.json are skipped, so a
    # runtime restart costs minutes, not the whole run.
    todo = [p for p in pools if p["address"] not in done_addrs]
    print(f"todo: {len(todo)} pools ({len(done_addrs)} already done)", flush=True)
    with ThreadPoolExecutor(max_workers=3) as ex:
        for done, (kind, val) in enumerate(ex.map(collect_one, enumerate(todo)), 1):
            if kind == "ok":
                out.append(val)
            else:
                failed.append(val)
                print(f"FAIL {val['address']} {val['error'][:80]}", flush=True)
            if done % 10 == 0:
                save_ckpt()
            if done % 50 == 0:
                print(f"[{len(out)+len(failed)}/{len(pools)}] ok={len(out)} fail={len(failed)} "
                      f"elapsed={time.time()-t0:.0f}s", flush=True)
    save_ckpt()
    out.sort(key=lambda p: p["created_ts"])

    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "web"), exist_ok=True)
    meta = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cohort": "pools created 2026-11-03 (24h window, 720-744h before 2026-12-03T15:00Z)",
        "intake_n": len(pools),
        "collected_n": len(out),
        "failed_n": len(failed),
        "failed": failed,
        "method": "megafilter intake + per-pool hourly OHLCV (aggregate=1, limit=1000, currency=usd)",
    }
    n_candles = sum(len(p["candles"]) for p in out)
    meta["candles_total"] = n_candles
    with open(os.path.join(ROOT, "data", "cohort.json"), "w") as f:
        json.dump({**meta, "pools": out}, f)

    compact = {"meta": meta, "pools": []}
    for p in out:
        compact["pools"].append({
            "a": p["address"].replace("solana_", ""),
            "n": p["name"],
            "d": p["dex"],
            "c": p["created_ts"],
            "r": round(p["reserve_usd"], 2),
            "s": p["status"],
            "k": [[c[0], sig(c[1], 6), sig(c[2], 6), sig(c[3], 6), sig(c[4], 6), sig(c[5], 4)] for c in p["candles"]],
        })
    with open(os.path.join(ROOT, "web", "backtest.json"), "w") as f:
        json.dump(compact, f, separators=(",", ":"))

    print(f"DONE ok={len(out)} fail={len(failed)} candles={n_candles} "
          f"elapsed={time.time()-t0:.0f}s")
    print(f"data/cohort.json: {os.path.getsize(os.path.join(ROOT,'data','cohort.json'))/1e6:.2f} MB")
    print(f"web/backtest.json: {os.path.getsize(os.path.join(ROOT,'web','backtest.json'))/1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
