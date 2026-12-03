# Demo video script — LongTail Sentinel (max 3 minutes)

Record: screen capture, 1280×720, voiceover in English. Target: 2 min 45 s.
Do NOT show any API key, wallet, seed phrase, or private data at any point.

## 0:00–0:20 — The problem (show: a CoinGecko token page + a messy DEX screener)
> "Solana has tens of thousands of long-tail tokens. Most research is a price
> chart and a vibe. If you hold one — or you're thinking about it — you want
> one straight answer: is this worth watching, and why? With numbers you can
> check."

## 0:20–0:50 — What it is (show: README + watchlist.json)
> "LongTail Sentinel is a due-diligence agent. You give it a watchlist of
> Solana tokens. It pulls live data from the CoinGecko API — price, market
> cap, FDV, seven-day volatility — pool liquidity from GeckoTerminal, and
> read-only data from Solana itself: token supply, mint and freeze
> authority, largest holders. Then it scores each token 0 to 100 and
> explains its verdict in plain language. It never trades, never signs,
> never moves funds. And it can discover long-tail tokens itself — run
> `python3 main.py --discover 10` and it finds new small caps to screen."

## 0:50–1:40 — Live run (show: terminal running `python3 main.py`)
> Run the command live. As verdicts print, narrate two:
> "ZEREBRO scores 85 — WATCH. Market cap 21 million, pool reserves over
> 1.4 million dollars, mint authority renounced. PQC scores 29 — AVOID:
> micro-cap 519 thousand, seven-day volatility 333 percent, and a 24-hour
> move of plus 1730 percent. Every reason names the exact figure behind
> it — nothing is invented."

## 1:40–2:20 — The outputs (show: dashboard.html, then brief.md)
> "The run writes three things: a JSON report for machines, a daily brief
> you can read in a minute, and this dashboard — the full decision log, so
> a judge can trace every verdict back to its data. It runs on the free
> CoinGecko tier with no key, and pool liquidity comes from GeckoTerminal —
> also free, no key. An Analyst key would unlock CoinGecko's own onchain
> endpoints and higher limits, but nothing in the score needs it."

## 2:20–2:45 — Close (show: dashboard footer / attribution)
> "LongTail Sentinel: grounded answers for the Solana long tail. Data by
> CoinGecko API. Try it — clone the repo, run one command, screen your own
> watchlist."

## Shots checklist
- [ ] Terminal: `python3 main.py` completing, verdicts visible
- [ ] `output/dashboard.html` open in browser (desktop)
- [ ] `output/brief.md` rendered
- [ ] No keys, wallets, or personal data visible in any frame
