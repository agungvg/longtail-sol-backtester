# LongTail Backtester — Scope Note

Built 2026-12-03/04 for the Long Tail hackathon, **Trading & Financial Markets** track.
Standalone project — separate repo/product from the LongTail SOL Screener
(AI Agents entry) and the Launchpad Survival Study (Analytics entry).
It answers a different question with a different method: *if you had traded
a rule on real Solana pool history — dead pools included — what would have
happened?*

## Idea (listing #1)
**DEX strategy backtester without survivorship bias.** Test rules on real
Solana pool history, including tokens and pools that have since died, which
CoinGecko keeps, with fees and slippage assumptions shown next to every
result. Data: pool OHLCV (hourly history), recent trades via pool state.

## What the tool does
1. **Cohort:** every Solana pool created in one fixed 24h window ~30 days
   ago (2026-11-03, the same window as the Survival Study's day-30 cohort,
   n=499) — no cherry-picking, no survivorship filter at intake.
2. **Data:** hourly OHLCV (USD) for each pool from creation to the snapshot,
   via CoinGecko `GET /onchain/networks/solana/pools/{pool}/ohlcv/hour`.
   Candles exist only for hours with trades; gaps mean no trading happened.
3. **Strategy Lab (in the browser, instant):** the user sets entry delay
   after pool creation, minimum first-hour volume, take-profit %, stop-loss %,
   max hold, position size, swap fee and slippage — the engine replays every
   pool and reports the outcome. Four canonical strategies are precomputed.
4. **Survivorship-bias toggle:** recompute the same strategy excluding pools
   that are dead today. The gap between the two numbers is the bias a
   backtest introduces when it drops the dead — on this cohort it turns out
   small, and it cuts the other way (the biggest winners were pools that
   pumped and then died; the trade had already exited). The panel reports
   the measured gap, whichever way it points.
5. **Results:** trades, win rate, median/mean return, total P&L on equal
   $100 positions, max drawdown, equity curve, best/worst trades, and how
   each trade exited (TP / SL / max-hold / ran out of candles).

## Entry / exit model (stated on the page)
- Entry: buy at the **open of the first hourly candle at or after**
  `created_at + entry_delay`. If no candle appears within 24h after the
  entry target, the pool is skipped (nothing to buy — no trades happened).
  The entry hour's volume must clear the minimum (default $100).
- Exit: the first later candle whose **high ≥ entry × (1 + TP)** exits at the
  TP price; whose **low ≤ entry × (1 − SL)** exits at the SL price; otherwise
  exit at the **close of the first candle at or after max-hold**.
- If candles run out before max-hold (pool stopped trading), exit at the
  **last traded close**.
- Costs: swap fee + slippage applied on entry and on exit (defaults:
  0.25% fee + 1% slippage each way). Every result shows the assumptions.
- Position: fixed size per trade (default $100), equal-weighted.

## Definitions (plain, on the page)
- **Alive today:** reserve ≥ $1,000 AND ≥1 trade in 24h (same as Survival Study).
- **Dead today:** reserve < $100.
- **Weak:** in between.
- **Win:** trade return after costs > 0.

## Data source (CoinGecko only)
- Cohort list: `GET /onchain/pools/megafilter` (Analyst plan),
  `networks=solana`, `pool_created_hour_min/max` 720–744h, `sort=pool_created_at_desc`.
- Candles: `GET /onchain/networks/solana/pools/{pool}/ohlcv/hour`
  (`aggregate=1`, `limit=1000`, `currency=usd`). One call per pool.
- No other API. The dashboard never calls CoinGecko from the browser and
  contains no API key — it reads the precomputed `web/backtest.json`.

## What it cannot do (honest limits, on the page)
- **Not live trading, not a signal service.** No wallet, no execution, no
  auto-buy. It replays history; it does not predict.
- **Exit at last traded close assumes a buyer exists.** A pool with no
  trades for days may not actually be sellable at that price — realised
  returns for dead pools are an upper bound.
- **Hourly candles only.** Intraday moves inside an hour are invisible;
  TP/SL fills are checked against hourly high/low, so a TP that was touched
  and reversed inside one hour still counts as a fill (optimistic).
- **One 24h launch window, one market regime.** Results describe Nov 3
  launches, not "Solana memecoins in general".
- **No MEV / failed-tx / gas costs.** Only swap fee + slippage are modelled.
- **Cohort intake is the megafilter index.** Pools that vanished from the
  index entirely before the snapshot never enter the sample — the same
  upward bias the Survival Study disclosed, now partly visible via the
  dead-pool toggle.
