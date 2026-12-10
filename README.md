# utuh007/btc-ledger-20261210

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/utuh007/btc-ledger-20261210/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/utuh007/btc-ledger-20261210/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A bot for the make.fun bounty BTC Ledger: Trade 3 Assets, Keep the Most BTC — it starts with 1 BTC of paper money, trades ETH, SOL and RAY against BTC on 15-minute candles, and is scored on final BTC × (1 − worst drawdown).

## Strategy

A buy-and-hold core (60% into ETH, 20% into RAY at the first candle of each, 6% trailing stop, rebuy 2% above the exit close) plus a 20% swing reserve that dip-buys causally — only at the trailing-16 low, at least 2.5% below the trailing-16 high, after a down close, and only while the 32-step trend is no worse than -1% (never catch a falling knife) — and exits on a 1.2% trailing stop. The shape is what the hindsight optimum does (buy the dip, sell near the peak, mostly RAY, ~2-hour holds); the trend filter is what makes it causal. See [STRATEGY.md](STRATEGY.md) for the full reasoning and [ANALYSIS.md](ANALYSIS.md) for the top-10 analysis and the robustness tests. Nothing in `main.py` replays the practice window: no timestamps, leg numbers, or practice prices.

## Practice result

Official `grade-local` on the practice window (Dec 1–4, 2026):

- **Score: 1,077,794,536,426 pBTC**
- Final BTC: 1,094,192,661,281 pBTC
- Worst drawdown: 14,986 ppm
- Trades: 4 (ETH 1, RAY 3), 0 of 864 decisions rejected
- Determinism: L1 regrade reproduced byte for byte

For comparison, v1 scored 1,070,279,478,128 pBTC with final 1,089,616,614,916 pBTC, drawdown 17,746 ppm and 2 trades. v2 also beats v1 on the mirrored (down) practice window, 0.907 vs 0.886 BTC.

## Run it

```sh
python3 main.py < candles.jsonl
```

One JSON candle per line on stdin, one JSON decision per line on stdout (`{"action":"hold"}` or `{"action":"buy","pct":N}` / `{"action":"sell","pct":N}`). Standard library only, no network, deterministic.

## Files

- `main.py` — the bot
- `STRATEGY.md` — how it decides, and why
- `ANALYSIS.md` — top-10 analysis, hindsight optimum, robustness windows
- `LICENSE` — MIT

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
