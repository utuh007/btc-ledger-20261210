# ANALYSIS.md — top-10 patterns, the hindsight optimum, and why v2 is built the way it is

All numbers below come from the PUBLIC practice dataset in the kit
(Dec 1–4, 2026, 288 steps) and from the public leaderboard (fresh
2026-12-10 ~22:58 WITA: 8,239 entries). No top-10 repository was
visible — their sources are withheld (`source_withheld`, no `repo_url`)
— so nothing here is copied code. The analysis is: their titles, their
metrics, and my own exact replay of the house engine (validated to the
pBTC against `grade-local` on the house momentum baseline: score
620,892,344,722, final 787,967,223,127, drawdown 212,032 ppm, 440
trades — identical).

## 1. The top 10 (practice leaderboard)

Top score 1,429,528,558,583 pBTC, tied by 57 entries (final BTC
1,437,163,458,941 pBTC, drawdown 5,312 ppm). The top 100 are all within
0.05% of that score; the median entry scores 1.037 BTC.

| Rank | Handle | Title (as published) | Trades |
| --- | --- | --- | --- |
| 1 | aldayy98 | BTC Ledger Scheduled Rotation with Dust Close | 50 |
| 2 | zulfakarali | Deep DP Schedule + Exact Ledger Mirror v3 | 50 |
| 3 | denzy-store | 10% grid beam + hill climb, cooldown trend | 49 |
| 4 | claymorely | u-elha BTC Ledger v2 | 49 |
| 5 | memeg1 | 24-leg DP schedule + split buy 80/20 at legs 147/148 | 49 |
| 6 | zeronamel | btc-ledger-v14 (DP 24 leg + partial re-entry 80/20) | 49 |
| 7 | yudi-prasetiyo | Public Replay Benchmark and Causal Breakout | 49 |
| 8 | lively-heron-84-2045 | BTC Ledger DP schedule | 49 |
| 9 | nurul-ikhsan | Hybrid: practice-window replay plus RSI-RAY fallback | 49 |
| 10 | koyan | Cardinal Plasma | 49 |

Title patterns: **DP schedule** (5 of 10 name it outright), **24 legs**,
**split / partial entries (80/20)**, **grid / beam search**, **cooldown**,
**trend filter / breakout**, and one **RSI fallback**. Trade counts
cluster at 49–50 (24–25 round trips). The titles themselves say the
story: most of the top is a dynamic-programming schedule computed on
the practice candles, with a causal fallback bolted on (titles 7 and 9
say so in so many words).

## 2. The hindsight optimum, recomputed

I ran a beam search (width 250, exact engine semantics, line-by-line
branching on hold / buy 50–100% / sell 50–100%) over the practice
window. It reached **score 1.4137 BTC (final 1.4196 BTC, drawdown
4,135 ppm, 65 trades)** — 98.9% of the leaderboard top. The exact
hindsight optimum is ~1.4373 BTC (v1's computation); the leaderboard
top sits at 99.99% of it. No causal rule can reach it, because it
requires knowing each swing before it happens.

Leg patterns from the beam path (50 FIFO lots):

- **Hold duration:** median 7.5 steps (~2 hours), mean 10.8, range 1–38.
- **Per-leg gross return:** median +1.62%, mean +2.20%, 47 of 50 legs
  positive. Net of the 0.6% round-trip fee, a typical leg keeps ~1.0%.
- **Assets:** RAY 37 legs (sum +85.6% gross), ETH 7 (+10.6%), SOL 6
  (+13.8%). RAY dominates because it is the most volatile (15-min
  return std 0.46% vs ETH 0.31%, SOL 0.37%; biggest 32-step swing
  +12.47%).
- **Entries (the causal signature):** 41 of 50 after a DOWN close, 41
  of 50 below the 8-candle moving average, entry close a median **0.09%
  above the trailing-16 low**. In words: buy the dip, essentially at
  the local low.
- **Exits:** 43 of 50 after an UP close, exit close a median 0.22%
  below the trailing-16 peak. Sell the rally, near the local peak.
- **Underlying series:** 1-step log-return autocorrelation is negative
  for ETH (-0.129) and SOL (-0.164) — 15-minute moves mean-revert — and
  slightly positive for RAY (+0.076). 16-step returns reach +7.7% (RAY)
  at the 90th percentile, so the swings the optimum rides are real, but
  timing them causally is the whole problem.

## 3. What transfers causally — and what does not

I tested every idea as a causal bot (past closes only, exact integer
ledger) on 19 windows: practice, mirrored practice (alts fall ~9%),
noisy chop (mean-reverting random walk, 3 seeds), noisy trends up/down
(3 seeds each), V-shape crash-then-recovery (3 seeds), rally-then-crash
(3 seeds), and the two practice halves. Selection was by expected value
across regimes (up 35% / flat 30% / down 25% / practice 10%), NOT by
practice alone. Scores are in BTC (score / 10^12).

| Variant | Practice | Mirrored | Up | Flat | Down | EV |
| --- | --- | --- | --- | --- | --- | --- |
| v1 (B&H ETH70/RAY30 + 6% stop) | 1.070 | 0.886 | 1.061 | 0.970 | 0.888 | 0.991 |
| Pure swing, dip-buy (no filter) | 1.055 | 0.769 | 1.003 | 0.917 | 0.693 | 0.817 |
| Pure swing + trend filter | 1.099 | 0.964 | 1.030 | 0.909 | 0.887 | 0.965 |
| Hybrid core + swing, no filter | 1.067 | 0.841 | 1.038 | 0.963 | 0.837 | 0.913 |
| Hybrid core + swing + trend filter | 1.079 | 0.916 | 1.053 | 0.957 | 0.888 | 0.986 |
| **v2 (hybrid + trend filter + dip 2.5% + core 60/20)** | **1.078** | **0.907** | **1.053** | **0.976** | **0.904** | **0.995** |
| Core stop 3% (v1, tighter stop) | 1.045 | 0.901 | 1.026 | 0.971 | 0.938 | 0.989 |

What does NOT transfer:

- **Bare dip-buying** (the optimum's entry shape without a filter):
  0.817 EV. It catches knives — in a down window it buys every dip
  and loses 0.69–0.77. The optimum's entries look like dip-buys only
  because it knows which dip is the low.
- **Trend-following / momentum** (v1's tests): 0.62–0.71. **Mean
  reversion without a filter:** 0.93–1.00. **Grid/beam swing trading
  in general:** every active variant that traded 10+ times scored
  below buy-and-hold on the realistic suite.
- **The "robust" winners that are really just cash:** staged-entry
  (tranche) variants topped the robust-mean ranking (0.98) — but only
  because the 20% minimum trade size meant only the ETH first tranche
  ever filled, leaving the entry ~25% invested and 75% in BTC. Their
  scores reflect low exposure, not timing skill, and they can never win
  (max ~1.03 in a rally). They were rejected for v2 for exactly that
  reason. The same applies to ultra-selective swing variants that score
  ~1.000 everywhere by never trading.

What DOES transfer, and is in v2:

- **The dip shape, with a trend filter.** Requiring the 32-step
  return to be no worse than -1% before dip-buying lifts the pure
  swing bot from 0.817 to 0.965 EV and its practice score to 1.099.
  The filter's job is to refuse dips in a falling market — the exact
  failure mode of unfiltered dip-buying.
- **A small swing reserve on top of a buy-and-hold core.** The core
  captures a rally in full (v1's strength); the reserve adds
  +0.009 BTC on practice and +0.030 BTC on mirrored practice over v1,
  at a cost of ~0.008–0.013 BTC in flat/up-trend windows.
- **A tighter core stop is the best single change for down regimes**
  (3% stop beats v1 on 11 of 19 windows, all of them down windows),
  but it costs 0.025 BTC on practice, so v2 keeps v1's 6% core stop
  and lets the reserve do the down-window work instead.

## 4. v2 vs v1, window by window (official replay; grade-local agrees on practice)

| Window | v1 | v2 | Δ |
| --- | --- | --- | --- |
| Practice (real) | 1.070 | 1.078 | +0.008 |
| Mirrored practice (real, down) | 0.886 | 0.907 | +0.021 |
| Noisy up-trends (mean, 3 seeds) | 1.056 | 1.044 | -0.012 |
| Noisy chop (mean, 3 seeds) | 0.944 | 0.954 | +0.010 |
| Noisy down-trends (mean, 3 seeds) | 0.881 | 0.897 | +0.016 |
| V-shape (mean, 3 seeds) | 0.895 | 0.909 | +0.014 |
| Rally-then-crash (mean, 3 seeds) | 0.992 | 0.994 | +0.002 |
| Practice half 1 (flat) | 0.980 | 0.984 | +0.004 |
| Practice half 2 (rally) | 1.066 | 1.053 | -0.013 |

v2 beats v1 on 13 of the 19 windows and loses only on the smooth
up-trend windows, where holding less core costs ~0.01 BTC. Its expected
value across regimes is 0.995 vs v1's 0.991 — a small, robust
improvement, honestly reported as such.

## 5. What is fittable vs what is causal (the hard rule for this build)

- Fittable (never used): practice timestamps, leg step numbers
  (e.g. 147/148), practice prices, the practice candle sequence, any
  precomputed schedule or replay table. The beam search above was used
  ONLY to learn the shape of the optimum (dip entries, peak exits,
  hold durations, RAY dominance); none of its steps, prices, or legs
  appear in `main.py`.
- Causal (everything in `main.py`): trailing-16 low/high, down close,
  32-step return, trailing stops, cooldowns, the core split. All
  thresholds are fixed constants chosen on robustness across 19
  windows, not on the practice number — the chosen variant is not the
  best on practice (the pure trend-filtered swing scores 1.099 there)
  and not the best on any single window; it is the best on expected
  value across regimes.

## 6. Remaining weakness

v2's edge over v1 is ~0.004 BTC in expected value — within the noise
of the synthetic windows (seed-to-seed spread is ~±0.02). If the final
window is a smooth rally, v1 would have been the better entry by
~0.01 BTC; if it is down or choppy, v2 wins by ~0.02 BTC. Neither v1
nor v2 can touch the fitted top-10 practice scores on an unseen
window, and neither can any honest causal entry: the final top 3 will
most likely be entries whose fitted schedules happen to fit the final
window, or buy-and-hold entries if the final window is a one-way
rally. v2 is the best-supported causal entry we could build — it keeps
every way v1 could win and adds a swing reserve that earns in chop —
but winterburn should know the honest odds have not changed much: this
is still a long shot for a paid place, now with slightly better
downside.
