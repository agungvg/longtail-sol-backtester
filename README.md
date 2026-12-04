# LongTail Backtester

Would your rule have survived the memecoin graveyard?

A backtester for new Solana pools that refuses to lie to you. It replays a
trading rule on real hourly price history — **including the pools that
died** — so the win rate you see is the win rate you would actually have
lived through. Built for the Long Tail hackathon (CoinGecko API × Superteam),
**Trading & Financial Markets** track. Standalone project — separate
repo/product from the LongTail SOL Screener (AI Agents entry) and the
Launchpad Survival Study (Analytics entry).

**Live demo:** https://longtail-sol-backtester.vercel.app/
**Demo video:** `demo-video-trading.mp4` (in the workdir, kept out of git —
Lyso posts it on X himself; see `SUBMISSION.md`).

## The question

Most backtests of "buy new memecoins" quietly drop the dead tokens — the
ones that rugged, faded to zero volume, or vanished from the index. Drop the
losers after the fact and any rule looks good. This tool replays your rule on
**every** pool created in one 24h window, dead or alive, and shows you the
gap: run the same strategy with the dead pools excluded and watch it get
flattered.

## Snapshot results

<!-- RESULTS: filled from web/results.json at build time; every figure below comes from that file. -->

Fee 0.25% + slippage 1% each way, $100 per trade, equal-weighted. The only
rule that roughly breaks even is the quick flip; aping at birth loses
money, waiting 24 hours is worse, and holding 30 days is the worst of all.

| Strategy | Trades | Win rate | Median | Mean | Total P&L | Max DD |
|----------|--------|----------|--------|------|-----------|--------|
| A — Ape at birth | 166 | 25.9% | −51.2% | −9.9% | −$1,644 | −$2,248 |
| B — Patient dip | 99 | 13.1% | −31.7% | −12.2% | −$1,210 | −$1,369 |
| C — Quick flip | 166 | 38.0% | −23.6% | +0.6% | +$96 | −$521 |
| D — Diamond hands | 166 | 10.8% | −72.0% | −24.2% | −$4,021 | −$5,179 |

Snapshot: 2026-12-03T16:44:03Z — cohort of 499 pools created 2026-11-03,
42,928 hourly candles. The Strategy Lab on the dashboard recomputes any
rule instantly from the same candles.

The survivorship-bias gap is small on this cohort — and it cuts the other
way. Excluding pools that are dead today barely moves the quick rules
(A: mean −9.9% → −10.5%; C: +0.6% → +0.6%) and makes the long hold look
worse (D: −24.2% → −30.5%), because the biggest winners were pools that
pumped and then died — the trade had already exited at take-profit before
the pool died. Dropping the dead removes winners too.

## Definitions

- **Alive today:** reserve ≥ $1,000 AND at least 1 trade in the last 24h.
- **Weak:** reserve $100–$1,000, or reserve ≥ $1,000 but zero trades in 24h.
- **Dead:** reserve < $100.
- **Cohort:** pools created 2026-11-03 (24h window, 720–744h before the
  2026-12-03 snapshot), found via CoinGecko megafilter.
- **Win:** trade return after costs > 0.

## Entry / exit model

- **Entry:** buy at the open of the first hourly candle at or after
  `created_at + entry delay`. Skipped if no candle appears within 24h after
  the entry target, or the entry hour's volume is below the minimum.
- **Exit:** first later candle whose high reaches entry × (1 + TP) exits at
  TP; whose low reaches entry × (1 − SL) exits at SL; otherwise exit at the
  close of the first candle at or after max hold; if candles run out first,
  exit at the last traded close.
- **Costs:** swap fee + slippage on entry and on exit (defaults 0.25% +
  1%). Position: fixed dollars per trade, equal-weighted.

## How CoinGecko API is used

All data comes from two endpoints:

```
GET /onchain/pools/megafilter
  networks=solana
  pool_created_hour_min / pool_created_hour_max   (720–744 for the cohort)
  sort=pool_created_at_desc
  include=dex

GET /onchain/networks/solana/pools/{pool}/ohlcv/hour
  aggregate=1  limit=1000  currency=usd
```

One megafilter page per 20 pools for the intake, then one OHLCV call per
pool. No other API. The collector needs a CoinGecko Pro API key (Analyst
plan); the dashboard itself never calls CoinGecko from the browser and
contains no API key — it reads the precomputed `web/backtest.json`
snapshot, and the Strategy Lab replays those candles in the browser.

## How Solana is used

The study analyses Solana onchain pool data: every pool in the cohort is a
Solana DEX pool (Pump.fun, PumpSwap, Meteora, Raydium, Orca and others),
discovered through CoinGecko's Solana onchain endpoints, and the strategies
it tests are rules for trading Solana pools. Read-only research over Solana
pool data — no wallet, no transaction, no execution.

## Setup

```bash
# 1. Copy the env template and add your CoinGecko Pro API key (never commit .env)
cp .env.example .env

# 2. Collect the cohort + hourly candles (writes data/cohort.json + web/backtest.json)
python3 collect.py

# 3. Run the canonical strategies (writes web/results.json)
python3 backtest.py --dump-results

# 4. View the dashboard
python3 -m http.server --directory web 8000
# open http://localhost:8000/
```

`collect.py` and `backtest.py` are stdlib-only Python 3 (the CoinGecko key
reaches requests only as a surrogate through the registered `custom.coingecko`
connection helper; the key is never in the file, in args, or in logs).

## Deploy

Static site, root directory `web`:

```bash
python3 vercel_deploy.py   # Vercel REST API, project longtail-sol-backtester
```

## Design identity — "The Graveyard Terminal"

The dashboard is styled as a trading-desk terminal, deliberately distinct
from the sibling Long Tail entries (which use CoinGecko lime + Solana
purple): near-black green-tinted background, phosphor terminal green
(#2bff88) + amber, monospace-first type, a scrolling ticker tape of the
four canonical results, a `$ longtail backtest …` prompt line with a
blinking cursor, and a candlestick strip in the hero. The mark is a pixel
gecko (phosphor green, amber eye) — a nod to CoinGecko, drawn as terminal
pixels, not a copy of their logo — in the topbar, the hero, and the favicon
(inline SVG data URI, so it ships inside `index.html`). Reading order is
deliberate: verdict (hero + stat cards) → "How to read this" → Strategy Lab →
results (equity, exits, bias gap, canonical strategies, best/worst trades) →
"Evidence & method" (provenance, cohort, definitions, method, limits). The Strategy Lab
uses preset cards (rule + P&L on each card), the equity curve draws itself
on load, the bias gap is shown as an explicit Δ line, and best/worst
trades are cards. A "How to read this" section and a Copy-results button
are included. No data or math changed — presentation only.

## Screenshots

- `docs/screenshots/desktop-hero.png` — hero + stat cards + Strategy Lab
- `docs/screenshots/desktop-results.png` — equity curve, exits, bias gap
- `docs/screenshots/desktop-trades.png` — canonical strategies + best/worst trades
- `docs/screenshots/mobile.png` — mobile layout
- `docs/screenshots/data-detail-desktop.png` — full page after the data-detail pass: COHORT panel, per-trade detail, definitions
- `docs/screenshots/data-detail-canon.png` — expanded canonical-strategy detail rows (exits, best/worst, dead-excluded, skip reasons)
- `docs/screenshots/data-detail-mobile.png` — mobile layout with the new detail sections

## Attribution

Data: [CoinGecko](https://www.coingecko.com/) Onchain API. Pool links go to
[GeckoTerminal](https://www.geckoterminal.com/solana).

## What it is not

No trading, no wallet, no auto-buy, no price predictions, no signals. A
backtest of one 24h launch window is not a promise about the next one —
not financial advice.
