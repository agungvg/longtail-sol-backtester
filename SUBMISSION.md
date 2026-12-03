# Trading & Financial Markets — Submission Pack (Long Tail Hackathon)

**Track:** Long Tail: Trading & Financial Markets with Coingecko Data
**Listing:** https://superteam.fun/earn/listing/long-tail-trading-and-financial-markets-with-coingecko-data/
**Deadline:** 15 Dec 2026 23:59 UTC (16 Dec 06:59 WIB) · Results: 22 Dec 2026
**Prizes:** 1st $3,000 / 2nd $2,000 / 3rd $1,250 USDC + 1-year CoinGecko API Lite plan; 4th/5th Analyst plan only.

> This is a **standalone project** — a different repo/product from the
> LongTail SOL Screener (AI Agents entry) and the Launchpad Survival Study
> (Analytics entry). It asks a different question (what would a trading rule
> have actually earned on real pool history, dead pools included?) with a
> different method (per-pool hourly OHLCV replay + an in-browser Strategy
> Lab), with its own collector, backtest engine, dashboard, repo and video.

## Copy-paste fields

**Link to Your Submission (live app):**
https://longtail-sol-backtester.vercel.app/

**Public GitHub repository:**
https://github.com/agungvg/longtail-sol-backtester

**Project name:**
LongTail Backtester

**One-line pitch:**
The "ape at birth" rule lost $1,644 on 166 real Solana pools — and dropping the dead pools doesn't flatter it. A backtester that refuses to lie.

**Description (trading-framed):**
LongTail Backtester replays a trading rule on real Solana pool history, dead
pools included. Cohort: every Solana pool created in one 24h window ~30 days
ago (2026-11-03, n=499), found via CoinGecko megafilter — no cherry-picking.
Per pool, hourly OHLCV in USD from creation to the snapshot (CoinGecko pool
OHLCV endpoint, one call per pool, 42,928 candles total). The Strategy Lab
lets you set entry delay, minimum entry-hour volume, take-profit, stop-loss,
max hold, position size, swap fee and slippage, and replays every pool
instantly in the browser: trades, win rate, median/mean return, total P&L on
equal $100 positions, max drawdown, equity curve, best/worst trades, and how
each trade exited. A survivorship-bias toggle recomputes the same strategy
excluding pools that are dead today — on this cohort the gap is small, and it
cuts the other way: excluding the dead barely moves the quick rules and makes
the long hold look worse, because the biggest winners were pools that pumped
and then died (the trade had already exited at take-profit). Headline results
(fee 0.25% + slippage 1% each way): "Ape at birth" (buy 1h after creation,
TP +100%, SL −50%, hold 7d) — 166 trades, 25.9% win, median −51.2%, total
−$1,644. "Patient dip" (wait 24h) — 99 trades, 13.1% win, −$1,210. "Quick
flip" (TP +50%, SL −25%, hold 48h) — 166 trades, 38.0% win, +$96, the only
rule that roughly breaks even. "Diamond hands" (TP +500%, SL −80%, hold 30d)
— 166 trades, 10.8% win, −$4,021. Four canonical strategies are precomputed
and reproducible with `python3 backtest.py`. Read-only: no wallet, no
execution, no auto-buy. Method and limits are printed on the page, including
that exits at last traded close assume a buyer exists and that hourly candles
miss intraday moves.

**What role does CoinGecko API play:**
CoinGecko data is core: the whole backtest is two endpoints — megafilter
for the cohort intake (`networks=solana`, 720–744h age window,
`sort=pool_created_at_desc`) and per-pool hourly OHLCV
(`GET /onchain/networks/solana/pools/{pool}/ohlcv/hour`, aggregate=1,
limit=1000, currency=usd). Every candle on the page comes from that data;
the dashboard itself never calls CoinGecko from the browser and contains no
API key — it reads the precomputed `web/backtest.json` snapshot.

**How does your project use Solana:**
It analyses Solana onchain data: every pool in the cohort is a Solana DEX
pool (Pump.fun, PumpSwap, Meteora, Raydium, Orca and others), discovered
through CoinGecko's Solana onchain endpoints, and the strategies it tests
are rules for trading Solana pools. Read-only research over Solana pool
data — no wallet, no transaction, no execution.

**Team members' X handles:**
@Agv992

**Demo video (≤3 min, YouTube / Loom / X link):**
TODO — Lyso posts demo-video-trading.mp4 on X himself and pastes the tweet URL here. File: ~/workspace/hackenproof/long-tail/trading/demo-video-trading.mp4 (kept out of git; do NOT upload it anywhere without his say-so).

**Tweet Link (optional):**
Same X post as the demo video, once posted.

**Feedback on building with CoinGecko API (optional):**
Building with the CoinGecko API was smooth — the docs were clear, the
Analyst plan covered the ~500 megafilter + OHLCV calls comfortably, and the
OHLCV response already carried everything the backtest needed (open/high/
low/close/volume per hour, in USD), so no per-trade calls were necessary.
One gotcha: the OHLCV list comes back newest-first, and candles exist only
for hours with trades — gaps are real information (nobody traded), not
missing data, and the engine treats them that way.

**Anything Else? (optional):**
—

**Confirmation checkbox:** tick "I confirm that I have reviewed the scope of this track..." at submit time.

## Checklist before submitting

- [ ] Live dashboard shows the real numbers (verify on https://longtail-sol-backtester.vercel.app/)
- [ ] demo-video-trading.mp4 recorded (≤3 min) and posted on X by Lyso; URL pasted above
- [ ] README has "How CoinGecko API is used" + "How Solana is used" + screenshots
- [ ] No secrets in repo (grep: no API key, no bot token; .env.example placeholders only)
- [ ] Lyso has logged in to Superteam with the right account before submitting
