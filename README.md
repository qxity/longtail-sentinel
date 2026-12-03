# LongTail Sentinel 🛰️

**A due-diligence agent for Solana long-tail tokens — every number traceable to data, nothing invented.**

Built for the Superteam Earn × CoinGecko hackathon, track **Long Tail: AI Agents with CoinGecko Data** (1–15 Dec 2026). This is a brand-new project, built from scratch on 3 Dec 2026 during the hackathon — not an existing project with a new feature.

> **What it does:** give it a watchlist of Solana tokens and it screens each one against live market + onchain data, then writes a scored verdict (WATCH / CAUTION / AVOID) with a decision log that explains *why* in plain language, citing the exact figures behind every call.
>
> **What it does NOT do:** trade, sign, or move funds. It is a research and monitoring agent — the track FAQ explicitly welcomes agents that don't trade.

## Demo

- 📹 Demo video (up to 3 min): *to be recorded — see `docs/VIDEO_SCRIPT.md` for the script*
- 🖼️ Screenshots: [`screenshots/dashboard-desktop.png`](screenshots/dashboard-desktop.png), [`screenshots/dashboard-mobile.png`](screenshots/dashboard-mobile.png), [`screenshots/brief.png`](screenshots/brief.png)
- 🧾 Sample output from the live run on 3 Dec 2026 (10 tokens): [`output/brief.md`](output/brief.md), [`output/report.json`](output/report.json), [`output/dashboard.html`](output/dashboard.html)

Live run, 3 Dec 2026 — 2 WATCH, 6 CAUTION, 2 AVOID (scores now spread
37–85, vs 64–79 before the fix — the new liquidity component and the
genuinely long-tail watchlist finally separate the tokens):

| Token | Verdict | Score | 24h | Market cap | Pool reserve |
|---|---|---|---|---|---|
| ZEREBRO | WATCH | 84.9 | −0.1% | $20,810,562 | $1,499,201 |
| ZCAT | WATCH | 71.4 | +7.7% | $20,080,893 | $479,269 |
| ELON | CAUTION | 66.7 | −3.1% | $15,023,611 | $218,793 |
| MPLX | CAUTION | 59.4 | −8.6% | $21,950,620 | $1,310,638 |
| CLAUDIA | CAUTION | 56.9 | −20.1% | $10,707,133 | $384,542 |
| SI | CAUTION | 54.0 | +27.0% | $19,266,456 | $375,183 |
| STONK | CAUTION | 50.5 | +29.2% | $46,953,690 | $2,640,114 |
| BLESS | AVOID | 44.3 | −22.8% | $22,072,191 | $5,297 |
| JELLYKIT | AVOID | 39.5 | — | $152,024 | $24,197 |
| PQC | AVOID | 37.0 | +1516.0% | $457,846 | $43,911 |

Data fill in this run: token supply 9/10, mint authority 8/10, pool
liquidity 10/10, holder concentration 0/10 (public RPC throttles that
method — see Limitations). PQC is the textbook catch: micro-cap with a
+1516% day and 327% 7-day volatility, flagged AVOID with the exact
figures. BLESS looks fine on market cap but its top pool holds only
$5,297 — the new liquidity component catches what price alone hides.

## Why this is useful

Long-tail Solana tokens are where the biggest information gap is: thousands of tokens, thin data, and most "research" is a screenshot of a price chart. A holder, a DAO treasurer, or a curious trader wants one straight answer — *is this token worth watching, and why?* — with every figure checkable. LongTail Sentinel answers that in ~3 minutes, for any watchlist, and re-runs daily with the same rules, so the verdicts are comparable over time.

## Setup

Requirements: Python 3.12+ only. **No dependencies to install** — the agent is stdlib-only.

```bash
git clone <repo-url>
cd coingecko-ai-agents
cp .env.example .env   # optional — see below
python3 main.py        # live screen of watchlist.json (10 tokens)
```

What you get: `output/report.json` (machine-readable), `output/brief.md` (daily brief), `output/dashboard.html` (static dashboard, no external requests).

```bash
python3 main.py        # live screen of watchlist.json (10 long-tail tokens)
python3 main.py --discover 8   # also discover + screen 8 more long-tail tokens
python3 main.py --top 8        # also screen 8 more top Solana-ecosystem tokens
python3 main.py --offline      # deterministic run on the bundled fixture (no network)
python3 -m unittest discover -s tests -v   # 12 unit tests for the scoring engine
python3 shot.py                # regenerate screenshots (needs Playwright chromium)
```

Edit the watchlist in [`watchlist.json`](watchlist.json) — CoinGecko ids, e.g. `{"id": "dogwifcoin", "name": "dogwifhat", "symbol": "wif"}`. (CoinGecko ids are verified against the API; e.g. Jupiter's JUP is `jupiter-exchange-solana`, WIF is `dogwifcoin` — the obvious ids return different coins or 404.) The default watchlist is genuinely long-tail: market caps $152k–$47M, picked live on 3 Dec 2026 — micro-caps JELLYKIT ($152k) and PQC ($458k) included.

### Discovery mode (`--discover N`)

The agent finds long-tail tokens itself instead of screening only famous
ones, from two free sources — no key needed:

1. **CoinGecko `/coins/markets`** (solana-ecosystem, pages 3–5): keep
   tokens with market cap $1M–$50M and 24h volume ≥ $100k; skip stables,
   wrapped assets and tokenised stocks/ETFs.
2. **GeckoTerminal trending pools**: the base-token mint of each trending
   Solana pool, resolved to its CoinGecko id via the free token endpoint.

Selection is written to [`discovered.json`](discovered.json) so it is
auditable. Verified 3 Dec 2026: `--discover 8` found FRAX, PREOPAI, ME,
NEET, QTC, ZYLO, HOME and CARV ($17.5M–$21.6M) and the 18-token run
produced 5 WATCH / 11 CAUTION / 2 AVOID (see
[`output-discover/`](output-discover/)).

### API keys (optional, never required)

The agent runs fully on the **free public CoinGecko API** — no key needed. A key only unlocks more:

| Key | What it unlocks |
|---|---|
| none (free public API) | `/coins/markets`, `/coins/{id}`, `/coins/{id}/market_chart`, `/search/trending` — plus GeckoTerminal onchain data (see below), also free with no key |
| `COINGECKO_API_KEY` (Pro / complimentary Analyst key) | + onchain token info & DEX pools (`/onchain/networks/solana/...`), higher limits |
| `COINGECKO_DEMO_API_KEY` | Demo-plan header on the public base |

```bash
# .env — copy from .env.example. NEVER commit a real key.
COINGECKO_API_KEY=
SOLANA_RPC_URL=https://api.mainnet-beta.solana.com   # public, read-only
```

> The complimentary Analyst key for hackathon builders must be claimed by the builder through the access form by **12 Dec 2026, 23:59 UTC** (it asks for your Earn profile). We did not claim it on anyone's behalf.

## How CoinGecko API is used

CoinGecko data is the core of the product — every score component is driven by it:

- **Discovery** — `GET /coins/markets?category=solana-ecosystem` finds top Solana tokens (`--top N`); `--discover N` scans pages 3–5 for the $1M–$50M band with real volume.
- **Price, market cap, FDV, 24h volume/change** — `GET /coins/{id}` (market_data). Drives the *size* and *momentum* score components and the FDV/circulating-supply check.
- **7-day volatility** — `GET /coins/{id}/market_chart?days=7` → realised daily volatility from log returns. Drives the *stability* component.
- **Trending** — `GET /search/trending` (used in exploration; watchlist curation).
- **Onchain liquidity — GeckoTerminal, free, no key** — `GET /networks/solana/tokens/{mint}` (total pool reserves, 24h volume, FDV, market cap) and `.../tokens/{mint}/pools` (top DEX pool). This is the *liquidity* score component and replaces the Pro-only onchain pool data: without an Analyst key the agent still sees real pool depth. GeckoTerminal allows 30 calls/min; the client paces at 2 s.
- **Onchain (with a Pro/Analyst key only)** — `GET /onchain/networks/solana/tokens/{mint}` and `.../tokens/{mint}/pools` for onchain price, FDV and top DEX pool liquidity/reserve. Without a key these endpoints return 401 and the agent degrades gracefully, saying so in the output instead of inventing numbers. (With GeckoTerminal above, the key is now a nice-to-have for higher limits, not a requirement for liquidity data.)
- **Attribution** — "Data by CoinGecko API" appears on the dashboard, in the brief, and in every report; pool data is credited to GeckoTerminal.

Rate limits are respected: 1.3 s courtesy delay between free-tier calls, retry with backoff on 429, and a 10-minute disk cache (`data/cache/`).

## How Solana is used

Solana is not a label here — the onchain checks change the verdict:

- **Token supply** — `getTokenSupply` (JSON-RPC, public endpoint).
- **Mint / freeze authority** — `getAccountInfo` with `jsonParsed`: a renounced mint authority and no freeze authority raise the *mint safety* score; a live mint or freeze authority lowers it. If the RPC is unavailable the agent records authority as **unknown** and scores it neutrally — it never claims safety it did not observe.
- **Holder concentration** — `getTokenLargestAccounts`: top-holder and top-5 share feed the *concentration* component. **Currently unavailable from this environment:** the public RPC returns 429 for this method even for a single call after 65 s gaps (verified 3 Dec 2026), and alternate public RPCs return 403/timeout for it; GeckoTerminal has no holders endpoint (404). The component is therefore down-weighted to 10% and scores neutrally with an honest reason, instead of guessing. A dedicated RPC endpoint removes this gap.
- **Pacing & resilience** — 2 s between the three RPC calls per token, 3 s between tokens, retry with backoff on 429/308/5xx and one retry on dropped connections; mint facts are cached 24 h (only when supply was actually fetched). The public RPC also drops connections under load, so a run may show some facts as unknown — the score degrades neutrally rather than failing.
- **Read-only, always** — the agent only calls read methods. It holds no wallet, signs nothing, and moves no funds. No private key is ever needed.

## How the score works

0–100, higher = safer to watch. Deterministic given the same inputs (covered by unit tests).

| Component | Weight | Driven by |
|---|---|---|
| Size | 20% | Market cap; FDV/circulating ratio (unlock overhang penalty) |
| Stability (7d) | 20% | Realised 7-day volatility from the CoinGecko chart |
| Momentum (24h) | 15% | Absolute 24h move — sharp spikes are a warning, not a buy signal |
| Concentration | 10% | Top-holder share from Solana largest accounts (down-weighted: often unavailable on the public RPC) |
| Mint safety | 15% | Mint/freeze authority from Solana account data |
| Liquidity | 20% | DEX pool reserves + 24h volume from GeckoTerminal (free, no key); thin reserves and volume ≫ reserves are penalised |

Verdicts: **≥70 WATCH** · **45–69 CAUTION** · **<45 AVOID**. Every verdict ships with a reason list that names the exact figure behind it (e.g. "only 49% of FDV circulating — unlock overhang", "top holder owns 42% of supply").

## Limitations (honest)

- **Holder concentration is unavailable** on the free public Solana RPC — `getTokenLargestAccounts` returns 429 even for a single call after 65 s gaps (verified 3 Dec 2026); alternate public RPCs return 403/timeout for it, and GeckoTerminal has no holders endpoint. The component is down-weighted to 10% and scores neutrally. A paid/dedicated RPC fixes this; the score degrades neutrally instead of guessing.
- **Scores can move a few points between runs** when the public RPC drops calls (mint authority unknown → neutral instead of renounced): e.g. JELLYKIT scored 52.0, then 39.5 across runs on 3 Dec 2026. The 24 h mint-fact cache dampens this; the verdicts for clear-cut tokens (ZEREBRO WATCH, PQC AVOID) did not change.
- **Free CoinGecko tier has no onchain endpoints** — pool liquidity and holder data from CoinGecko need a Pro/Analyst key. Pool liquidity is now covered by GeckoTerminal (free, no key); only CoinGecko's own onchain endpoints and higher limits still need the key.
- **Scores are due-diligence signals, not investment advice.** A WATCH verdict means "worth monitoring", never "buy".
- **Known data quirk handled:** CoinGecko ids are not always the obvious ticker — the code resolves ids via the API and reports NO DATA (instead of a wrong score) when an id returns nothing.

## Project layout

```
main.py            # the agent: CoinGecko + GeckoTerminal clients, Solana RPC, scoring, outputs
watchlist.json     # default 10-token long-tail watchlist (CoinGecko ids)
discovered.json    # tokens found by the last --discover run (auditable selection)
shot.py            # screenshot generator (Playwright)
tests/             # 12 unit tests + offline fixture (deterministic)
docs/VIDEO_SCRIPT.md  # 3-minute demo video script
output/            # report.json, brief.md, dashboard.html (generated)
output-discover/   # same, for the last --discover run
screenshots/        # dashboard-desktop/mobile.png, brief.png
.env.example       # key config template (no real keys)
```

## Submission checklist (per listing)

- [x] Public GitHub repo (this repo)
- [x] README with setup steps + `.env.example` (no real keys)
- [x] "How CoinGecko API is used" + "How Solana is used" sections (above)
- [x] 3 screenshots (desktop dashboard, mobile dashboard, daily brief)
- [ ] Demo video ≤ 3 min (script ready in `docs/VIDEO_SCRIPT.md` — to be recorded)
- [x] CoinGecko attribution wherever data is shown
- [x] Built during the hackathon (3 Dec 2026, new project)
- [x] No API keys committed; no fabricated results

---
*Data by CoinGecko API. Solana data via public JSON-RPC (read-only). LongTail Sentinel never trades, signs, or moves funds.*
