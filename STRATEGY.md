# STRATEGY.md — BTC Ledger entry v2 (@number41)

## The idea in one paragraph

A buy-and-hold core plus a small, strictly trend-filtered swing reserve.
The core buys 60% of the starting 1 BTC into ETH and 20% into RAY at the
first candle of each and holds, with a 6% per-asset trailing stop and a
rebuy at 2% above the exit close (v1's core, re-weighted). The remaining
20% is a swing reserve that dip-buys causally: only when an asset's close
is within 0.3% of its trailing-16 low, at least 2.5% below its
trailing-16 high, after a down close, AND its 32-step return is no worse
than -1%. The swing lot exits on a 1.2% trailing stop and waits 4 steps
before re-entering the same asset.

## Why this shape

On the practice window (Dec 1–4, 2026) ETH/BTC rose +9.51%, RAY/BTC
+9.86% and SOL/BTC +7.08%, and every active rule v1 tested lost to
buy-and-hold — so the core still does the heavy lifting. What v2 adds is
the one active element that survived honest testing on windows the bot
had never seen: dip-buying with a trend filter. Without the filter,
dip-buying loses on every down/chop window we built, because most dips
keep dipping. With it, the swing reserve added value on both real-data
windows we have (practice and its mirror) while staying close to v1
everywhere else. See ANALYSIS.md for the numbers.

## How the bot decides, mechanically

- **Exact integer math.** Prices arrive as decimal integer strings in
  pBTC; the bot compares and multiplies them as Python ints only. All
  thresholds are basis points via cross-multiplication (`k * 10000 <
  peak * (10000 - 600)` for the 6% stop, and so on); no float ever
  touches money.
- **Own ledger, mirroring the engine.** The bot tracks its BTC balance,
  quantities, latest closes and pending orders exactly as the replay
  engine does, so total holdings E is exact. A buy spends
  `floor(E × pct / 100)`, capped at what the BTC balance affords after
  pending buys, and the sent `pct` is recomputed from the capped spend —
  so a buy is never rejected for insufficient BTC.
- **Separate lots.** Core and swing quantities are tracked separately
  per asset because the engine only sees one combined position. A sell
  of one lot computes its pct from that lot's quantity alone, capped at
  the lot's quantity, so it never eats into the other lot.
- **Fill inference.** An order decided on an asset's line fills at that
  asset's next candle open, so when the next line for that asset arrives
  exactly one step (15 min) later the bot settles the fill at that line's
  open; if the line arrives later (a gap in the candles) the order is
  treated as rejected, exactly as the engine does. A sell of a whole lot
  always closes that lot.
- **Determinism.** No randomness, no clock, no network, no I/O besides
  stdin/stdout. Two runs on the same candles give byte-identical answers
  (verified locally and by `grade-local`'s L1 regrade).
- **Robustness.** A malformed line, an unknown asset, or a non-positive
  price is answered `hold`, so the bot stays in lockstep whatever
  arrives. It reads until EOF and exits cleanly. One harmless artefact:
  a stop that fires on the very last step is rejected by the engine as
  `after_end` and counts as a hold (seen once, on a synthetic chop
  window); the closing sale still sells the position at its latest
  close, so it costs nothing. The bot cannot know a step is the last one.

## Practice results (official `grade-local`, process driver)

- **Score 1,077,794,536,426 pBTC (1.0778 BTC); final BTC
  1,094,192,661,281 pBTC; worst drawdown 14,986 ppm; 4 trades (ETH 1,
  RAY 3); 0 of 864 decisions rejected; L1 regrade reproduced byte for
  byte.**
- v1 for comparison: score 1.0703 BTC, final 1.0896 BTC, drawdown
  17,746 ppm, 2 trades. v2 gains +0.0075 BTC on practice with a
  shallower drawdown, and +0.021 BTC on the mirrored (down) practice
  window (0.907 vs 0.886).

## What v2 took from the top-10 analysis, and what it did not copy

Took: the optimum's price-triggered shape — buy near the trailing-16
low, sell near the trailing peak, short holds (median 7.5 steps),
mostly RAY — implemented as causal rules with a trend filter, and the
split-entry idea (partial re-entry) implemented as a 20% reserve rather
than a fixed schedule. Did NOT copy: any precomputed schedule, practice
timestamps, leg numbers, practice prices, or a replay table. There is
nothing in `main.py` that names a step, a price, or a date from the
practice window; every decision is computed from past closes only.

## Main weakness

The entry is still mostly passive, so its final-window result is
dominated by whether ETH and RAY rise or fall against BTC over Dec
11–14 — a direction nothing in the practice window can predict. The
swing reserve only helps when dips are followed by recoveries; in a
smooth rally it rarely fires (the reserve then sits in BTC), and in a
steady grind down the trend filter keeps it out entirely, so the entry
behaves like a smaller v1 core. If the final window is a strong rally,
v1's full 70/30 core would beat v2 by ~0.01 BTC; if it is down or
choppy, v2 wins by ~0.02 BTC. The honest expectation across regimes is
a wash of about +0.004 BTC in v2's favour (see ANALYSIS.md) — a small,
robust improvement, not a breakthrough. No causal rule can reproduce
the top-10 practice scores: they sit at 99.99% of the exact hindsight
optimum and are fitted to candles the final window will not repeat.
