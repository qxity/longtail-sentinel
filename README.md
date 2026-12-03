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

Live run with the Analyst key, 3 Dec 2026 — 3 WATCH, 7 CAUTION, 0 AVOID
(scores 47.9–79.6). Holder concentration now comes from CoinGecko Pro
top_holders (10/10 filled) and pool reserves from Pro onchain token
data — the two gaps that used to be neutral are now real signals:

| Token | Verdict | Score | 24h | Market cap | Pool reserve |
|---|---|---|---|---|---|
| ZCAT | WATCH | 79.6 | −5.4% | $19,270,560 | $474,455 |
| ZEREBRO | WATCH | 75.3 | +0.4% | $20,982,385 | $1,508,661 |
| STONK | WATCH | 74.2 | +14.4% | $43,524,889 | $2,551,492 |
| CLAUDIA | CAUTION | 66.0 | −25.1% | $10,206,059 | $391,355 |
| SI | CAUTION | 66.0 | +32.8% | $20,258,799 | $399,411 |
| ELON | CAUTION | 63.9 | −3.5% | $15,049,610 | $219,542 |
| MPLX | CAUTION | 63.7 | −9.4% | $22,119,717 | $1,320,714 |
| JELLYKIT | CAUTION | 50.0 | — | $158,267 | $24,337 |
| PQC | CAUTION | 49.0 | +1319.3% | $415,922 | $43,722 |
| BLESS | CAUTION | 47.9 | −20.4% | $22,549,870 | $5,297 |

Data fill in this run: token supply 9/10, mint authority 10/10 (Pro token
info backs up the RPC), pool liquidity 10/10 (Pro onchain), holder
concentration **10/10** (Pro top_holders). The headline catch is
ZEREBRO: it scored 84.9 WATCH when concentration was neutral, but Pro
top_holders shows its top holder owns **46.0%** of supply (top 5: 63.3%)
— it now scores 75.3, still WATCH but honestly flagged. BLESS is the
other catch: top holder 30.0%, top 5 own 79.6%, and its top pool holds
only $5,297. PQC moved from AVOID (37.0) to CAUTION (49.0) because its
holders are genuinely spread out (top holder 9.3%) — the model now
rewards that, while still flagging its 321% 7-day volatility and
+1319% day. Two identical Pro runs 20 minutes apart produced identical
scores, so the verdicts are stable when the data is real.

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
ones. **With an Analyst key** it uses the CoinGecko **megafilter**
(`/onchain/pools/megafilter`, Solana, FDV $1M–$50M, 24h volume ≥ $100k),
resolving each pool's base token to its CoinGecko id via the Pro token
endpoint. Without a key it falls back to two free sources:

1. **CoinGecko `/coins/markets`** (solana-ecosystem, pages 3–5): keep
   tokens with market cap $1M–$50M and 24h volume ≥ $100k; skip stables,
   wrapped assets and tokenised stocks/ETFs.
2. **GeckoTerminal trending pools**: the base-token mint of each trending
   Solana pool, resolved to its CoinGecko id via the free token endpoint.

Selection is written to [`discovered.json`](discovered.json) so it is
auditable. Verified 3 Dec 2026 with the Analyst key: `--discover 8` via
the megafilter found QI, JOB, QTC, FLOAT, MIHAO, PIPPIN, BATON and NEET
($1.3M–$21.0M) and the 18-token run produced 5 WATCH / 13 CAUTION /
0 AVOID — NEET scored 83.2 (best of the run) and QTC was caught with a
55.8% top holder (see [`output-discover/`](output-discover/)). Free-mode
verification the same day found FRAX, PREOPAI, ME, NEET, QTC, ZYLO, HOME
and CARV ($17.5M–$21.6M), 5 WATCH / 11 CAUTION / 2 AVOID.

### API keys (optional, never required)

The agent runs fully on the **free public CoinGecko API** — no key needed. A key only unlocks more:

| Key | What it unlocks |
|---|---|
| none (free public API) | `/coins/markets`, `/coins/{id}`, `/coins/{id}/market_chart`, `/search/trending` — plus GeckoTerminal onchain data (see below), also free with no key |
| `COINGECKO_API_KEY` (Pro / complimentary Analyst key) | + onchain token info & DEX pools (`/onchain/networks/solana/...`), **top holders** (`/top_holders`), token security info (`/info`: GT score, holder distribution, mint/freeze authority, honeypot flag, developer holding), and pool discovery via the **megafilter** (`/onchain/pools/megafilter`, Analyst tier) — plus higher limits (500k calls, 500 RPM on the complimentary Analyst plan) |
| `COINGECKO_DEMO_API_KEY` | Demo-plan header on the public base |

```bash
# .env — copy from .env.example. NEVER commit a real key.
COINGECKO_API_KEY=
SOLANA_RPC_URL=https://api.mainnet-beta.solana.com   # public, read-only
```

> The complimentary Analyst key for hackathon builders must be claimed by the builder through the access form by **12 Dec 2026, 23:59 UTC** (it asks for your Earn profile). The builder claimed it on 3 Dec 2026; the key is never committed and never printed — in this workspace it lives in the registered `custom.coingecko` connection and is injected only for approved Pro API calls. With the key, holder concentration fills 10/10 (it was 0/10 on the public RPC) and discovery runs on the megafilter.

## How CoinGecko API is used

CoinGecko data is the core of the product — every score component is driven by it:

- **Discovery** — `GET /coins/markets?category=solana-ecosystem` finds top Solana tokens (`--top N`); `--discover N` scans pages 3–5 for the $1M–$50M band with real volume. **With an Analyst key, discovery runs on the megafilter first** (`GET /onchain/pools/megafilter?networks=solana&fdv_usd_min=1000000&fdv_usd_max=50000000&h24_volume_usd_min=100000`) — pools straight from CoinGecko's onchain data, resolved to CoinGecko ids via the Pro token endpoint (verified live 3 Dec 2026).
- **Price, market cap, FDV, 24h volume/change** — `GET /coins/{id}` (market_data). Drives the *size* and *momentum* score components and the FDV/circulating-supply check.
- **7-day volatility** — `GET /coins/{id}/market_chart?days=7` → realised daily volatility from log returns. Drives the *stability* component.
- **Trending** — `GET /search/trending` (used in exploration; watchlist curation).
- **Holder concentration — CoinGecko Pro top_holders (Analyst key)** — `GET /onchain/networks/solana/tokens/{mint}/top_holders` returns the ranked holders with percentages and labels. This is the *concentration* score component (restored to 20% weight now that the data is real) and replaces the Solana RPC call the public endpoint throttles: in the Dec 2026 Pro run it filled 10/10 tokens. The biggest catch it found: ZEREBRO's top holder owns **46.0%** of supply (top 5: 63.3%) — the token that scored 84.9 WATCH with concentration neutral now scores honestly lower. The `/info` endpoint's holder distribution (top_10 share) is recorded as a cross-check.
- **Token security — CoinGecko Pro token info (Analyst key)** — `GET /onchain/networks/solana/tokens/{mint}/info` returns the GT score, mint/freeze authority, honeypot flag and developer holding percentage. It is the authoritative backup when the Solana RPC leaves mint/freeze authority "unknown", and a honeypot flag penalises the *mint safety* component.
- **Onchain liquidity — CoinGecko Pro token data (Analyst key)** — `GET /onchain/networks/solana/tokens/{mint}` returns total pool reserves and 24h volume; this is now the primary *liquidity* source, with GeckoTerminal as fallback. GeckoTerminal (free, no key) — `GET /networks/solana/tokens/{mint}` (total pool reserves, 24h volume, FDV, market cap) and `.../tokens/{mint}/pools` (top DEX pool) — still fills the component when no key is set.
- **Attribution** — "Data by CoinGecko API" appears on the dashboard, in the brief, and in every report; pool data is credited to GeckoTerminal when it is the source.

Rate limits are respected: 1.3 s courtesy delay between free-tier calls, retry with backoff on 429, and a 10-minute disk cache (`data/cache/`).

## How Solana is used

Solana is not a label here — the onchain checks change the verdict:

- **Token supply** — `getTokenSupply` (JSON-RPC, public endpoint).
- **Mint / freeze authority** — `getAccountInfo` with `jsonParsed`: a renounced mint authority and no freeze authority raise the *mint safety* score; a live mint or freeze authority lowers it. If the RPC is unavailable the agent records authority as **unknown** and scores it neutrally — it never claims safety it did not observe.
- **Holder concentration** — `getTokenLargestAccounts`: top-holder and top-5 share feed the *concentration* component. **With an Analyst key this is no longer needed:** CoinGecko Pro `/top_holders` fills it for every token (10/10 in the Dec 2026 run) and the RPC call is skipped as a source — the component is scored from Pro data, with the RPC as a fallback only when no key is set. Without a key the public RPC returns 429 for this method even for a single call after 65 s gaps (verified 3 Dec 2026), and alternate public RPCs return 403/timeout for it; GeckoTerminal has no holders endpoint (404). The component then scores neutrally with an honest reason, instead of guessing. A dedicated RPC endpoint also removes this gap.
- **Pacing & resilience** — 2 s between the three RPC calls per token, 3 s between tokens, retry with backoff on 429/308/5xx and one retry on dropped connections; mint facts are cached 24 h (only when supply was actually fetched). The public RPC also drops connections under load, so a run may show some facts as unknown — the score degrades neutrally rather than failing.
- **Read-only, always** — the agent only calls read methods. It holds no wallet, signs nothing, and moves no funds. No private key is ever needed.

## How the score works

0–100, higher = safer to watch. Deterministic given the same inputs (covered by unit tests).

| Component | Weight | Driven by |
|---|---|---|
| Size | 20% | Market cap; FDV/circulating ratio (unlock overhang penalty) |
| Stability (7d) | 15% | Realised 7-day volatility from the CoinGecko chart |
| Momentum (24h) | 10% | Absolute 24h move — sharp spikes are a warning, not a buy signal |
| Concentration | 20% | Top-holder share — CoinGecko Pro top_holders with an Analyst key (10/10 filled), else Solana largest accounts, else neutral |
| Mint safety | 15% | Mint/freeze authority from Solana account data (Pro token info as backup) + honeypot flag |
| Liquidity | 20% | DEX pool reserves + 24h volume — CoinGecko Pro onchain token data with a key, GeckoTerminal (free) as fallback; thin reserves and volume ≫ reserves are penalised |

Verdicts: **≥70 WATCH** · **45–69 CAUTION** · **<45 AVOID**. Every verdict ships with a reason list that names the exact figure behind it (e.g. "only 49% of FDV circulating — unlock overhang", "top holder owns 42% of supply").

## Limitations (honest)

- **Holder concentration needs the Analyst key** (or a dedicated RPC). Without a key, the free public Solana RPC returns 429 for `getTokenLargestAccounts` even for a single call after 65 s gaps (verified 3 Dec 2026); alternate public RPCs return 403/timeout for it, and GeckoTerminal has no holders endpoint. The component then scores neutrally at 20% weight. With the Analyst key, CoinGecko Pro `/top_holders` fills it 10/10 (verified 3 Dec 2026).
- **Scores can move a few points between runs** when the public RPC drops calls (mint authority unknown → neutral instead of renounced): e.g. JELLYKIT scored 52.0, then 39.5 across runs on 3 Dec 2026. The 24 h mint-fact cache dampens this, and with an Analyst key the Pro token info backs up mint/freeze authority; the verdicts for clear-cut tokens (ZEREBRO WATCH, PQC AVOID) did not change.
- **Without an Analyst key, CoinGecko's own onchain endpoints are unavailable** — pool liquidity falls back to GeckoTerminal (free, no key) and discovery falls back to `/coins/markets` pages + trending pools; holder concentration is neutral. The complimentary Analyst key is free until 31 Dec 2026.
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
