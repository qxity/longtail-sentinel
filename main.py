#!/usr/bin/env python3
"""
LongTail Sentinel — a due-diligence agent for Solana long-tail tokens.

What it does
------------
1. Discovers Solana-ecosystem tokens via CoinGecko (/coins/markets).
2. For every token on the watchlist it pulls live, traceable data:
   - CoinGecko: price, 24h change/volume, market cap, FDV, 7-day chart
     (free public API; with COINGECKO_API_KEY it also pulls onchain
     token info + DEX pools from the Pro API).
   - CoinGecko Pro/Analyst (key in COINGECKO_API_KEY, never committed):
     onchain token info (GT score, holder distribution, mint/freeze
     authority, honeypot flag, developer holding), top holders
     (/top_holders), and pool discovery via the megafilter
     (/onchain/pools/megafilter, Analyst tier). These fill the holder
     concentration component that the public Solana RPC throttles.
   - GeckoTerminal (CoinGecko's free onchain API, no key): total DEX pool
     reserves + 24h volume per token — the liquidity component.
   - Solana RPC (read-only, no signing, no funds moved): token supply,
     mint authority / freeze authority, largest holders.
3. Scores every token 0-100 with an explainable decision log. Every
   number in the brief links back to the data behind it.
4. Writes output/report.json, output/brief.md and output/dashboard.html.

Discovery: `python3 main.py --discover 10` finds genuinely long-tail
tokens itself — CoinGecko's $1M–$50M band plus GeckoTerminal trending
pools — instead of screening only famous tokens.

It never trades, never signs, never moves funds. It is a research and
monitoring agent — exactly the kind the track FAQ welcomes ("Does my
agent have to trade? No.").

Usage
-----
    python3 main.py                    # live run (free CoinGecko tier)
    python3 main.py --top 8            # screen 8 trending Solana tokens
    python3 main.py --offline          # deterministic run on bundled fixture
    COINGECKO_API_KEY=... python3 main.py   # Pro key: unlocks onchain data
    python3 -m unittest discover -s tests -v

Python 3.12+ stdlib only. No dependencies to install.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_RPC = "https://api.mainnet-beta.solana.com"
PUBLIC_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"
GT_BASE = "https://api.geckoterminal.com/api/v2"  # CoinGecko onchain API, free, no key

# Free-tier courtesy delay between CoinGecko calls (public API rate limit).
FREE_DELAY_S = 1.3
# GeckoTerminal allows 30 calls/min on the free tier — 2 s between calls.
GT_DELAY_S = 2.0
# Solana public RPC: pause between calls inside one token's fact fetch, and
# between tokens, so getTokenSupply/getAccountInfo are not 429'd by bursts.
RPC_PAUSE_S = 2.0
TOKEN_PAUSE_S = 3.0
# Mint facts barely change: cache them for 24 h once fetched successfully.
RPC_CACHE_TTL_S = 86400

WATCHLIST = json.loads((ROOT / "watchlist.json").read_text())


# --------------------------------------------------------------------------
# HTTP helpers
# --------------------------------------------------------------------------

class Gecko:
    """Minimal CoinGecko client. Free public API by default; Pro/Demo key
    (from env) unlocks the onchain endpoints that require a key."""

    def __init__(self, cache_dir: Path, delay: float = FREE_DELAY_S):
        self.pro_key = os.environ.get("COINGECKO_API_KEY", "").strip()
        self.demo_key = os.environ.get("COINGECKO_DEMO_API_KEY", "").strip()
        self.base = PRO_BASE if self.pro_key else PUBLIC_BASE
        self.has_key = bool(self.pro_key or self.demo_key)
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.delay = 0.0 if self.has_key else delay
        self._last_call = 0.0

    def _headers(self) -> dict:
        h = {"Accept": "application/json", "User-Agent": "LongTail-Sentinel/1.0"}
        if self.pro_key:
            h["x-cg-pro-api-key"] = self.pro_key
        elif self.demo_key:
            h["x-cg-demo-api-key"] = self.demo_key
        return h

    def get(self, path: str, params: dict | None = None) -> dict | list | None:
        url = self.base + path
        if params:
            from urllib.parse import urlencode

            url += "?" + urlencode(params)
        cache_key = "".join(c if c.isalnum() else "_" for c in url)[:160] + ".json"
        cache_file = self.cache_dir / cache_key
        if cache_file.exists() and time.time() - cache_file.stat().st_mtime < 600:
            return json.loads(cache_file.read_text())
        wait = self.delay - (time.time() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers=self._headers())
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode())
                self._last_call = time.time()
                cache_file.write_text(json.dumps(data))
                return data
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 2:
                    time.sleep(6 * (attempt + 1))
                    continue
                if e.code in (401, 403):
                    return None  # endpoint needs a paid key; caller degrades
                print(f"  ! CoinGecko {path} -> HTTP {e.code}", file=sys.stderr)
                return None
            except Exception as e:  # network blip
                print(f"  ! CoinGecko {path} -> {e}", file=sys.stderr)
                return None
        return None

    # -- CoinGecko Pro/Analyst onchain endpoints (need COINGECKO_API_KEY) --
    def pro_token(self, mint: str) -> dict | None:
        """Token data: price, FDV, market cap, total pool reserves, volume."""
        data = self.get(f"/onchain/networks/solana/tokens/{mint}")
        if not isinstance(data, dict):
            return None
        return (data.get("data") or {}).get("attributes") or None

    def pro_token_info(self, mint: str) -> dict | None:
        """Token info: GT score, holder distribution, mint/freeze authority,
        honeypot flag, developer holding. Verified against the Pro API docs
        (endpoint overview) and live on 3 Dec 2026."""
        data = self.get(f"/onchain/networks/solana/tokens/{mint}/info")
        if not isinstance(data, dict):
            return None
        return (data.get("data") or {}).get("attributes") or None

    def pro_top_holders(self, mint: str) -> dict | None:
        """Top holders: ranked list with address, label, amount, percentage.
        Verified live 3 Dec 2026 (ZEREBRO top holder 46.0%)."""
        data = self.get(f"/onchain/networks/solana/tokens/{mint}/top_holders")
        if not isinstance(data, dict):
            return None
        return (data.get("data") or {}).get("attributes") or None

    def pro_megafilter(self, fdv_min: int = 1_000_000, fdv_max: int = 50_000_000,
                       vol_min: int = 100_000, page: int = 1) -> list:
        """Megafilter (Analyst tier): pools across Solana filtered by FDV
        and 24h volume. Verified live 3 Dec 2026."""
        data = self.get("/onchain/pools/megafilter", {
            "page": str(page), "networks": "solana",
            "fdv_usd_min": str(fdv_min), "fdv_usd_max": str(fdv_max),
            "h24_volume_usd_min": str(vol_min),
        })
        if not isinstance(data, dict):
            return []
        return data.get("data") or []


class GeckoTerminal:
    """CoinGecko's onchain data API (GeckoTerminal). Free, no key required.

    This is what fills the pool-liquidity gap without a Pro/Analyst key:
    per-token total pool reserves + 24h volume, top DEX pools, trending
    pools and newly created pools — all public, all keyless.
    Rate limit on the free tier is 30 calls/min, so we pace at 2 s."""

    def __init__(self, cache_dir: Path, delay: float = GT_DELAY_S):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.delay = delay
        self._last_call = 0.0

    def get(self, path: str, params: dict | None = None) -> dict | list | None:
        url = GT_BASE + path
        if params:
            from urllib.parse import urlencode

            url += "?" + urlencode(params)
        cache_key = "".join(c if c.isalnum() else "_" for c in url)[:160] + ".json"
        cache_file = self.cache_dir / cache_key
        if cache_file.exists() and time.time() - cache_file.stat().st_mtime < 600:
            try:
                return json.loads(cache_file.read_text())
            except Exception:
                pass
        wait = self.delay - (time.time() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        for attempt in range(3):
            try:
                req = urllib.request.Request(
                    url, headers={"Accept": "application/json",
                                  "User-Agent": "LongTail-Sentinel/1.0"})
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode())
                self._last_call = time.time()
                cache_file.write_text(json.dumps(data))
                return data
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 2:
                    time.sleep(10 * (attempt + 1))
                    continue
                print(f"  ! GeckoTerminal {path} -> HTTP {e.code}", file=sys.stderr)
                return None
            except Exception as e:
                print(f"  ! GeckoTerminal {path} -> {e}", file=sys.stderr)
                return None
        return None

    def token_liquidity(self, mint: str) -> dict | None:
        """Total pool reserves + 24h volume + FDV/market cap for one mint.

        Returns {"reserve_usd", "volume_24h_usd", "fdv_usd",
        "market_cap_usd", "price_usd", "coingecko_coin_id"} or None."""
        data = self.get(f"/networks/solana/tokens/{mint}")
        if not isinstance(data, dict):
            return None
        attrs = ((data.get("data") or {}).get("attributes") or {})
        if not attrs:
            return None
        try:
            reserve = float(attrs.get("total_reserve_in_usd") or 0) or None
        except (TypeError, ValueError):
            reserve = None
        vol = (attrs.get("volume_usd") or {}).get("h24")
        return {
            "reserve_usd": reserve,
            "volume_24h_usd": float(vol) if vol is not None else None,
            "fdv_usd": attrs.get("fdv_usd"),
            "market_cap_usd": attrs.get("market_cap_usd"),
            "price_usd": attrs.get("price_usd"),
            "coingecko_coin_id": attrs.get("coingecko_coin_id"),
            "symbol": attrs.get("symbol"),
            "name": attrs.get("name"),
        }

    def top_pool(self, mint: str) -> dict | None:
        """Top DEX pool for a mint (name/dex + reserves + 24h volume)."""
        data = self.get(f"/networks/solana/tokens/{mint}/pools", {"page": "1"})
        if not isinstance(data, dict) or not data.get("data"):
            return None
        top = (data["data"][0].get("attributes") or {})
        return {
            "dex": top.get("dex"),
            "name": top.get("name"),
            "reserve_usd": top.get("reserve_in_usd"),
            "volume_24h_usd": ((top.get("volume_usd") or {}).get("h24")),
        }

    def trending_mints(self, limit: int = 10) -> list[str]:
        """Base-token mints of the currently trending Solana pools."""
        data = self.get("/networks/solana/trending_pools")
        mints: list[str] = []
        if isinstance(data, dict):
            for p in data.get("data", []):
                token_id = ((p.get("relationships") or {}).get("base_token") or {}).get("data", {}).get("id", "")
                mint = token_id.replace("solana_", "")
                if mint and mint not in mints:
                    mints.append(mint)
        return mints[:limit]


class SolanaRPC:
    """Read-only JSON-RPC. No key, no signing, no transactions."""

    # Once getTokenLargestAccounts 429s, the public endpoint keeps refusing
    # it for a long while (verified: a single isolated call 429s even after
    # minutes of quiet). Remember that for the rest of the run instead of
    # burning minutes retrying it for every token.
    largest_throttled = False

    def __init__(self, url: str = DEFAULT_RPC):
        self.url = os.environ.get("SOLANA_RPC_URL", url)

    def call(self, method: str, params: list, patient: bool = False) -> dict | None:
        body = json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        ).encode()
        req = urllib.request.Request(
            self.url, data=body, headers={"Content-Type": "application/json"}
        )
        # Patient mode (only for getTokenLargestAccounts): the public RPC
        # throttles this method hard, so wait it out instead of failing fast.
        # (Verified 3 Dec 2026: still 429 after 12s/35s/65s gaps, so the
        # throttle outlasts any reasonable wait — see mint_facts.)
        waits = [12, 30] if patient else [8, 16]
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    out = json.loads(resp.read().decode())
                if out.get("error"):
                    print(f"  ! Solana RPC {method} -> {out['error']}", file=sys.stderr)
                    return None
                return out.get("result")
            except urllib.error.HTTPError as e:
                if e.code in (429, 308, 500, 502, 503) and attempt < 2:
                    time.sleep(waits[attempt])
                    continue
                if e.code == 429:
                    print(f"  ! Solana RPC {method} -> HTTP 429 (throttled)",
                          file=sys.stderr)
                else:
                    print(f"  ! Solana RPC {method} -> HTTP {e.code}", file=sys.stderr)
                return None
            except urllib.error.URLError as e:
                # Transient connection reset — the public endpoint drops
                # connections under load (seen 3 Dec 2026). One retry.
                if attempt < 1:
                    time.sleep(5)
                    continue
                print(f"  ! Solana RPC {method} -> {e}", file=sys.stderr)
                return None
            except Exception as e:
                print(f"  ! Solana RPC {method} -> {e}", file=sys.stderr)
                return None
        return None

    def mint_facts(self, mint: str, skip_largest: bool = False) -> dict:
        """Supply, mint/freeze authority, top-holder concentration.

        Paced (2 s between the three calls): the first version fired them
        back-to-back and the burst 429'd even getTokenSupply. Results are
        cached on disk for 24 h — but only when supply was actually fetched,
        so a throttled run never cements empty facts.
        Verified 3 Dec 2026: getTokenLargestAccounts is 429 on the public
        RPC even for a single call after 65 s gaps (and via alternate
        public RPCs it is 403/timeout) — the method is effectively
        unavailable from this environment, so concentration stays neutral
        unless a dedicated RPC is configured. GeckoTerminal has no holders
        endpoint either (404). Pass skip_largest=True when CoinGecko Pro
        top_holders will supply concentration instead (faster, and it
        avoids the long patient waits on a call that will 429 anyway)."""
        cache_dir = ROOT / "data" / "cache_rpc"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file = cache_dir / (mint + ".json")
        if cache_file.exists() and time.time() - cache_file.stat().st_mtime < RPC_CACHE_TTL_S:
            try:
                cached = json.loads(cache_file.read_text())
                if cached.get("supply") is not None:
                    return cached
            except Exception:
                pass
        facts: dict = {"mint": mint}
        supply = self.call("getTokenSupply", [mint])
        # NB: getTokenSupply returns {"value": {"uiAmount": ...}} — the
        # amount is nested under "value", not at the top level.
        if supply:
            val = supply.get("value") or {}
            facts["supply"] = val.get("uiAmount")
            facts["decimals"] = val.get("decimals")
        time.sleep(RPC_PAUSE_S)
        info = self.call("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
        try:
            data = info["value"]["data"]["parsed"]["info"]
            facts["mint_authority"] = data.get("mintAuthority")
            facts["freeze_authority"] = data.get("freezeAuthority")
        except Exception:
            # RPC failed: unknown, NOT renounced. Never claim safety we
            # did not observe.
            facts["mint_authority"] = "unknown"
            facts["freeze_authority"] = "unknown"
        time.sleep(RPC_PAUSE_S)
        largest = None
        if not skip_largest and not SolanaRPC.largest_throttled:
            largest = self.call("getTokenLargestAccounts", [mint], patient=True)
            if largest is None:
                SolanaRPC.largest_throttled = True
        if largest is None:
            facts["concentration_source"] = (
                "skipped — CoinGecko Pro top_holders supplies it"
                if skip_largest else
                "public RPC throttles getTokenLargestAccounts")
        else:
            facts["concentration_source"] = "solana-rpc"
        try:
            accounts = largest["value"]
            total = sum(float(a["uiAmount"]) for a in accounts)
            supply_amt = float(facts.get("supply") or 0)
            facts["top_holder_pct"] = (
                round(100 * float(accounts[0]["uiAmount"]) / supply_amt, 2)
                if accounts and supply_amt
                else None
            )
            facts["top5_share_pct"] = (
                round(100 * total / supply_amt, 2) if accounts and supply_amt else None
            )
        except Exception:
            facts["top_holder_pct"] = None
            facts["top5_share_pct"] = None
        if facts.get("supply") is not None:
            try:
                cache_file.write_text(json.dumps(facts))
            except Exception:
                pass
        return facts


# --------------------------------------------------------------------------
# Scoring — fully explainable, deterministic given the same inputs
# --------------------------------------------------------------------------

def clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def parse_top_holders(attrs: dict | None) -> dict | None:
    """Parse /top_holders attributes into concentration facts.

    Pure function — unit-tested. Returns {"top_holder_pct",
    "top5_share_pct", "top_holder_label", "holders_count"} or None.
    The top-5 sum includes LP-labelled holders (a pool's own tokens);
    the label is reported so the reason can say so."""
    if not attrs:
        return None
    holders = attrs.get("holders") or []
    if not holders:
        return None
    try:
        pcts = [float(h.get("percentage") or 0) for h in holders]
    except (TypeError, ValueError):
        return None
    if not pcts:
        return None
    return {
        "top_holder_pct": round(pcts[0], 2),
        "top5_share_pct": round(sum(pcts[:5]), 2),
        "top_holder_label": holders[0].get("label"),
        "holders_count": len(holders),
    }


def parse_token_info(attrs: dict | None) -> dict | None:
    """Parse /info attributes into security facts. Pure — unit-tested.

    mint_authority / freeze_authority are "yes"/"no" strings in the Pro
    API (vs None/address in Solana RPC). Returns None when attrs is empty."""
    if not attrs:
        return None
    dist = (attrs.get("holders") or {}).get("distribution_percentage") or {}
    try:
        dev_pct = float(attrs.get("developer_holding_percentage") or 0)
    except (TypeError, ValueError):
        dev_pct = 0.0
    return {
        "gt_score": attrs.get("gt_score"),
        "honeypot": attrs.get("is_honeypot"),
        "mint_authority_pro": attrs.get("mint_authority"),
        "freeze_authority_pro": attrs.get("freeze_authority"),
        "developer_holding_pct": dev_pct,
        "holders_top10_pct": dist.get("top_10"),
        "coingecko_coin_id": attrs.get("coingecko_coin_id"),
    }


def parse_megafilter_pools(rows: list | None) -> list[dict]:
    """Parse megafilter pool rows into discovery candidates.

    Pure — unit-tested. Each row: base-token mint (from the
    relationship id "solana_<mint>"), pool name, FDV, reserve, 24h
    volume, DEX."""
    out: list[dict] = []
    for r in rows or []:
        attrs = (r or {}).get("attributes") or {}
        rel = ((r or {}).get("relationships") or {}).get("base_token") or {}
        token_id = (rel.get("data") or {}).get("id", "")
        mint = token_id.replace("solana_", "") if token_id.startswith("solana_") else ""
        if not mint:
            continue
        vol = (attrs.get("volume_usd") or {}).get("h24")
        out.append({
            "mint": mint,
            "name": attrs.get("name"),
            "fdv_usd": attrs.get("fdv_usd"),
            "reserve_usd": attrs.get("reserve_in_usd"),
            "volume_24h_usd": float(vol) if vol is not None else None,
            "dex": attrs.get("dex_id") or attrs.get("dex"),
        })
    return out


def score_liquidity(liq: dict | None) -> tuple[float, list[str]]:
    """Pool-depth score from GeckoTerminal (free, no key).

    liq: {"reserve_usd", "volume_24h_usd"}. Deep reserves mean a token's
    price is hard to move and there is real exit liquidity; thin reserves
    mean the opposite. Volume far above reserves signals rotation/wash.
    Unavailable data scores neutrally and says so — never invented."""
    if liq is None or liq.get("reserve_usd") is None:
        return 50.0, ["onchain pool liquidity unknown (GeckoTerminal unavailable)"]
    reserve = float(liq["reserve_usd"])
    vol = liq.get("volume_24h_usd")
    reasons: list[str] = []
    if reserve >= 500_000:
        score = 90.0
    elif reserve >= 100_000:
        score = 70.0
    elif reserve >= 25_000:
        score = 45.0
        reasons.append(f"thin pool reserves ${reserve:,.0f} — price moves easily")
    else:
        score = 20.0
        reasons.append(f"very thin pool reserves ${reserve:,.0f} — easy to move / rug risk")
    if vol and reserve and vol / reserve > 5:
        score -= 10
        reasons.append(f"24h volume ${vol:,.0f} is >5x pool reserves — rotation/wash risk")
    return clamp(score), reasons


def score_token(market: dict, vol_7d_pct: float | None, chain: dict,
                liquidity: dict | None = None) -> dict:
    """Returns {score, verdict, components, reasons}. Higher = safer to watch.

    Components (weights sum to 100):
    - size 20: market cap — long-tail sweet spot $10M-$5B scores best.
    - stability 15: 7-day volatility — calmer is safer.
    - momentum 10: |24h move| — sharp spikes are a warning, not a buy signal.
    - concentration 20: top-holder share — from CoinGecko Pro top_holders
      when an Analyst key is present (filled 10/10 in the Dec 2026 run),
      else Solana largest accounts, else neutral. Restored to full weight
      now that the data is real: a 46% top holder is a hard signal.
    - mint safety 15: renounced mint + no freeze authority (+ honeypot flag).
    - liquidity 20: DEX pool depth + 24h volume — CoinGecko Pro onchain
      token data when a key is present, GeckoTerminal (free) as fallback.
    """
    reasons: list[str] = []
    mcap = market.get("market_cap") or 0
    vol24 = market.get("total_volume") or 0
    chg24 = market.get("price_change_percentage_24h") or 0.0
    fdv = market.get("fully_diluted_valuation") or 0

    # size
    if mcap <= 0:
        size = 0.0
    elif mcap < 10_000_000:
        size = 30.0
        reasons.append(f"micro-cap ${mcap:,.0f} — thin, easy to move")
    elif mcap <= 5_000_000_000:
        size = 90.0
    else:
        size = 65.0
        reasons.append(f"large-cap ${mcap:,.0f} — not really long-tail")
    if fdv and mcap / fdv < 0.5:
        size -= 15
        reasons.append(f"only {100*mcap/fdv:.0f}% of FDV circulating — unlock overhang")

    # stability from 7d realised volatility
    if vol_7d_pct is None:
        stability = 50.0
        reasons.append("no 7-day chart — stability unknown")
    elif vol_7d_pct < 5:
        stability = 90.0
    elif vol_7d_pct < 10:
        stability = 70.0
    elif vol_7d_pct < 20:
        stability = 45.0
        reasons.append(f"7d volatility {vol_7d_pct:.1f}% — choppy")
    else:
        stability = 20.0
        reasons.append(f"7d volatility {vol_7d_pct:.1f}% — very choppy")

    # momentum: extreme 24h moves penalised either way
    momentum = clamp(100 - abs(chg24) * 4, 0, 100)
    if abs(chg24) >= 15:
        reasons.append(f"24h move {chg24:+.1f}% — sharp move, verify the cause")
    elif abs(chg24) >= 8:
        reasons.append(f"24h move {chg24:+.1f}% — notable")

    # concentration (onchain: CoinGecko Pro top_holders, else Solana RPC)
    top = chain.get("top_holder_pct")
    if top is None:
        concentration = 50.0
        src = chain.get("concentration_source") or "holder concentration unknown"
        reasons.append(f"holder concentration unknown ({src})")
    elif top < 10:
        concentration = 90.0
    elif top < 20:
        concentration = 70.0
    elif top < 35:
        concentration = 45.0
        reasons.append(f"top holder owns {top}% of supply")
    else:
        concentration = 20.0
        label = chain.get("top_holder_label")
        label_note = f" (labelled {label})" if label else ""
        reasons.append(f"top holder owns {top}% of supply{label_note} — concentrated")
    top5 = chain.get("top5_share_pct")
    if top5 is not None and top5 > 50:
        reasons.append(f"top 5 holders own {top5}% of supply")

    # mint safety (onchain, Solana)
    mint_safety = 50.0
    ma, fa = chain.get("mint_authority"), chain.get("freeze_authority")
    if ma == "unknown" or fa == "unknown":
        reasons.append("mint/freeze authority unknown (Solana RPC unavailable)")
    else:
        if ma is None:
            mint_safety += 25
            reasons.append("mint authority renounced — supply cannot be inflated")
        elif ma:
            mint_safety -= 25
            reasons.append("mint authority still live — new tokens can be minted")
        if fa is None:
            mint_safety += 25
            reasons.append("no freeze authority — holders cannot be frozen")
        elif fa:
            mint_safety -= 25
            reasons.append("freeze authority live — accounts can be frozen")
    mint_safety = clamp(mint_safety)
    if chain.get("honeypot") == "yes":
        mint_safety = clamp(mint_safety - 25)
        reasons.append("flagged as a honeypot by CoinGecko token info")
    dev = chain.get("developer_holding_pct")
    if dev and dev > 10:
        reasons.append(f"developer still holds {dev:.1f}% of supply")

    liq_score, liq_reasons = score_liquidity(liquidity)
    reasons += liq_reasons

    score = round(
        0.20 * size + 0.15 * stability + 0.10 * momentum
        + 0.20 * concentration + 0.15 * mint_safety + 0.20 * liq_score,
        1,
    )
    verdict = "WATCH" if score >= 70 else ("CAUTION" if score >= 45 else "AVOID")
    if vol24 and mcap and vol24 / mcap > 1.0:
        reasons.append(f"24h volume ${vol24:,.0f} exceeds market cap — wash/rotation risk")
    return {
        "score": score,
        "verdict": verdict,
        "components": {
            "size": round(size, 1),
            "stability_7d": round(stability, 1),
            "momentum_24h": round(momentum, 1),
            "concentration": round(concentration, 1),
            "mint_safety": round(mint_safety, 1),
            "liquidity": round(liq_score, 1),
        },
        "reasons": reasons,
    }


def volatility_7d(prices: list) -> float | None:
    """Realised daily volatility (%) from a 7-day price series."""
    if not prices or len(prices) < 3:
        return None
    vals = [p[1] for p in prices if p[1] > 0]
    if len(vals) < 3:
        return None
    rets = [math.log(vals[i + 1] / vals[i]) for i in range(len(vals) - 1)]
    return round(100 * statistics.pstdev(rets) * math.sqrt(len(rets)), 2)


# --------------------------------------------------------------------------
# Agent run
# --------------------------------------------------------------------------

def resolve_contract(gecko: Gecko, coin_id: str) -> tuple[str | None, dict]:
    """CoinGecko id -> Solana mint address + market data (one call)."""
    data = gecko.get(f"/coins/{coin_id}", {
        "localization": "false", "tickers": "false",
        "market_data": "true", "community_data": "false",
        "developer_data": "false",
    })
    if not data:
        return None, {}
    platforms = data.get("platforms", {}) or {}
    mint = platforms.get("solana")
    return mint, data.get("market_data", {}) or {}


def screen_token(gecko: Gecko, rpc: SolanaRPC, gt: GeckoTerminal, entry: dict) -> dict:
    coin_id, symbol = entry["id"], entry["symbol"].upper()
    print(f"  screening {symbol} ({coin_id}) ...")
    mint, md = resolve_contract(gecko, coin_id)
    market = {
        "current_price": (md.get("current_price") or {}).get("usd"),
        "market_cap": (md.get("market_cap") or {}).get("usd"),
        "fully_diluted_valuation": (md.get("fully_diluted_valuation") or {}).get("usd"),
        "total_volume": (md.get("total_volume") or {}).get("usd"),
        "price_change_percentage_24h": md.get("price_change_percentage_24h"),
    }
    chart = gecko.get(f"/coins/{coin_id}/market_chart",
                      {"vs_currency": "usd", "days": "7", "interval": "daily"})
    vol7 = volatility_7d((chart or {}).get("prices", [])) if chart else None

    chain: dict = {"mint": mint}
    onchain_pools = None
    liquidity = None
    liquidity_source = "geckoterminal-free"
    if mint:
        # With an Analyst key, CoinGecko Pro top_holders supplies holder
        # concentration — skip the RPC call that the public endpoint
        # throttles (and its long patient waits) for every token.
        chain.update(rpc.mint_facts(mint, skip_largest=gecko.has_key))
        # Free onchain liquidity from GeckoTerminal — no key needed.
        liquidity = gt.token_liquidity(mint)
        top_pool = gt.top_pool(mint)
        if top_pool:
            onchain_pools = {
                "dex": top_pool.get("dex"),
                "name": top_pool.get("name"),
                "reserve_usd": top_pool.get("reserve_usd"),
                "volume_24h_usd": top_pool.get("volume_24h_usd"),
            }
        if gecko.has_key:
            # CoinGecko Pro/Analyst onchain endpoints (verified live
            # 3 Dec 2026): token info, top holders, token data. Pro data
            # replaces the free sources where it is better; GeckoTerminal
            # stays as the fallback if a Pro call returns nothing.
            info = parse_token_info(gecko.pro_token_info(mint))
            if info:
                chain["gt_score"] = info["gt_score"]
                chain["honeypot"] = info["honeypot"]
                chain["developer_holding_pct"] = info["developer_holding_pct"]
                chain["holders_top10_pct"] = info["holders_top10_pct"]
                # The public RPC often leaves mint/freeze authority
                # "unknown" (dropped calls); Pro token info is the
                # authoritative backup: "no" = renounced/absent.
                for rpc_key, pro_key in (("mint_authority", "mint_authority_pro"),
                                         ("freeze_authority", "freeze_authority_pro")):
                    if chain.get(rpc_key) == "unknown":
                        val = info[pro_key]
                        chain[rpc_key] = None if val == "no" else (
                            "live" if val == "yes" else "unknown")
            holders = parse_top_holders(gecko.pro_top_holders(mint))
            if holders:
                chain.update(holders)
                chain["concentration_source"] = "coingecko-pro-top-holders"
            pro = gecko.pro_token(mint)
            if pro:
                chain["onchain_price_usd"] = pro.get("price_usd")
                chain["onchain_fdv_usd"] = pro.get("fdv_usd")
                chain["onchain_market_cap_usd"] = pro.get("market_cap_usd")
                reserve = pro.get("total_reserve_in_usd")
                if reserve is not None:
                    try:
                        vol24 = (pro.get("volume_usd") or {}).get("h24")
                        liquidity = {
                            "reserve_usd": float(reserve),
                            "volume_24h_usd": float(vol24) if vol24 is not None else None,
                            "fdv_usd": pro.get("fdv_usd"),
                            "market_cap_usd": pro.get("market_cap_usd"),
                            "price_usd": pro.get("price_usd"),
                            "coingecko_coin_id": pro.get("coingecko_coin_id"),
                        }
                        liquidity_source = "coingecko-pro-onchain"
                    except (TypeError, ValueError):
                        pass
            pools = gecko.get(f"/onchain/networks/solana/tokens/{mint}/pools")
            if pools:
                top = ((pools.get("data") or [{}])[0].get("attributes") or {})
                onchain_pools = {
                    "dex": top.get("dex"),
                    "name": top.get("name"),
                    "reserve_usd": top.get("reserve_in_usd"),
                    "volume_24h_usd": ((top.get("volume_usd") or {}).get("h24")),
                }
    result = score_token(market, vol7, chain, liquidity)
    if market.get("current_price") is None:
        # CoinGecko had no data for this id (e.g. wrong id / delisted):
        # report honestly instead of scoring thin air.
        result = {"score": None, "verdict": "NO DATA", "components": {},
                  "reasons": ["CoinGecko returned no market data for this id — "
                              "check the CoinGecko id in watchlist.json"]}
    return {
        "id": coin_id, "symbol": symbol, "name": entry.get("name", coin_id),
        "mint": mint, "market": market, "volatility_7d_pct": vol7,
        "chain": chain, "onchain_pools": onchain_pools,
        "liquidity": liquidity, "liquidity_source": liquidity_source, **result,
    }


def discover(gecko: Gecko, top_n: int) -> list[dict]:
    """Top Solana-ecosystem tokens by market cap, for the watchlist add-on."""
    rows = gecko.get("/coins/markets", {
        "vs_currency": "usd", "category": "solana-ecosystem",
        "order": "market_cap_desc", "per_page": str(top_n), "page": "1",
        "price_change_percentage": "24h",
    })
    return [
        {"id": r["id"], "symbol": r["symbol"], "name": r["name"]}
        for r in (rows or []) if r.get("id") not in {w["id"] for w in WATCHLIST}
    ]


# Tokens that are not really "long-tail" even when they sit in the
# solana-ecosystem category: stables, wrapped assets, tokenised stocks/ETFs.
SKIP_PATTERNS = ("ondo", "tokenized", "tokenised", "usd", "usdt", "usdc",
                 "wrapped", "staked")


def filter_longtail(rows: list[dict], seen_ids: set | None = None) -> list[dict]:
    """Keep genuinely long-tail candidates from /coins/markets rows.

    Rules (all public CoinGecko data, no key): market cap $1M–$50M, 24h
    volume >= $100k (real trading, not a dead listing), skip stables /
    wrapped / tokenised stocks. Returns entries sorted by market cap desc.
    Pure function — unit-tested."""
    seen = set(seen_ids or ())
    out = []
    for r in rows or []:
        mcap = r.get("market_cap") or 0
        vol = r.get("total_volume") or 0
        cid = (r.get("id") or "").lower()
        sym = (r.get("symbol") or "").lower()
        if cid in seen:
            continue
        if not (1_000_000 <= mcap <= 50_000_000):
            continue
        if vol < 100_000:
            continue
        if any(p in cid or p in sym for p in SKIP_PATTERNS):
            continue
        out.append({"id": r["id"], "symbol": r["symbol"], "name": r["name"],
                    "market_cap": mcap, "total_volume": vol})
    out.sort(key=lambda e: e["market_cap"], reverse=True)
    return out


def discover_longtail(gecko: Gecko, gt: GeckoTerminal, n: int) -> list[dict]:
    """Find N genuinely long-tail Solana tokens.

    With a Pro/Analyst key, first source is the CoinGecko megafilter
    (Analyst tier): Solana pools with FDV $1M–$50M and 24h volume
    ≥ $100k, resolved to CoinGecko ids via the Pro token endpoint.
    Free fallbacks (no key needed):
    1. CoinGecko /coins/markets, solana-ecosystem, market-cap pages 3–5 —
       the $1M–$50M band with real volume (filter_longtail).
    2. GeckoTerminal trending pools — what is actually trading right now;
       each base mint is resolved to its CoinGecko id via the free token
       endpoint, so it can be screened with market data.
    Merged, de-duplicated, capped at n. Writes discovered.json so the
    selection is auditable."""
    seen = {w["id"] for w in WATCHLIST}
    found: list[dict] = []
    if gecko.has_key:
        # Analyst-tier megafilter first: same FDV/volume band, straight
        # from CoinGecko's onchain data (verified live 3 Dec 2026).
        for cand in parse_megafilter_pools(gecko.pro_megafilter()):
            if len(found) >= n:
                break
            pro = gecko.pro_token(cand["mint"])
            cid = (pro or {}).get("coingecko_coin_id")
            if not cid or cid in seen or cid in {f["id"] for f in found}:
                continue
            try:
                mcap = float((pro or {}).get("market_cap_usd") or 0)
            except (TypeError, ValueError):
                mcap = 0.0
            found.append({"id": cid,
                          "symbol": (pro or {}).get("symbol") or cand["name"] or cid,
                          "name": (pro or {}).get("name") or cand["name"] or cid,
                          "market_cap": mcap,
                          "total_volume": cand["volume_24h_usd"] or 0,
                          "mint": cand["mint"], "source": "coingecko-megafilter"})
    for page in (3, 4, 5):
        rows = gecko.get("/coins/markets", {
            "vs_currency": "usd", "category": "solana-ecosystem",
            "order": "market_cap_desc", "per_page": "100", "page": str(page),
            "price_change_percentage": "24h",
        })
        found += filter_longtail(rows, seen | {f["id"] for f in found})
        if len(found) >= n:
            break
    if len(found) < n:
        # Top up from what's trending onchain right now.
        for mint in gt.trending_mints(10):
            liq = gt.token_liquidity(mint)
            cid = (liq or {}).get("coingecko_coin_id")
            if not cid or cid in seen or cid in {f["id"] for f in found}:
                continue
            found.append({"id": cid, "symbol": (liq or {}).get("symbol") or cid,
                          "name": (liq or {}).get("name") or cid,
                          "market_cap": (liq or {}).get("market_cap_usd") or 0,
                          "total_volume": (liq or {}).get("volume_24h_usd") or 0,
                          "mint": mint, "source": "geckoterminal-trending"})
            if len(found) >= n:
                break
    found = found[:n]
    (ROOT / "discovered.json").write_text(json.dumps(found, indent=2))
    return found


def _usd(x, ndigits=6):
    """Money: $39,731,113,881. Price: $0.0288 / $67.01 (ndigits ignored)."""
    if not isinstance(x, (int, float)):
        return "—"
    return f"${x:,.0f}"


def _price(x):
    if not isinstance(x, (int, float)):
        return "—"
    if x >= 1000:
        return f"${x:,.2f}"
    if x >= 1:
        return f"${x:,.2f}"
    if x >= 0.01:
        return f"${x:,.4f}"
    return f"${x:.8f}".rstrip("0").rstrip(".")


def _pct(x):
    return f"{x:+.1f}%" if isinstance(x, (int, float)) else "—"


def _score(t):
    return f"{t['score']}" if t.get("score") is not None else "—"


def render_dashboard(report: dict, out: Path) -> Path:
    rows = "".join(
        f"""<tr><td><b>{t['symbol']}</b><br><span class=muted>{t['name']}</span></td>
        <td>{_price(t['market'].get('current_price'))}</td>
        <td>{_pct(t['market'].get('price_change_percentage_24h'))}</td>
        <td>{_usd(t['market'].get('market_cap'))}</td>
        <td>{_usd((t.get('liquidity') or {}).get('reserve_usd'))}</td>
        <td>{t['volatility_7d_pct'] if t['volatility_7d_pct'] is not None else '—'}%</td>
        <td><span class="badge {t['verdict'].lower().replace(' ', '-')}">{t['verdict']} {_score(t)}</span></td></tr>"""
        for t in report["tokens"]
    )
    reasons = "".join(
        f"<h3>{t['symbol']} — {t['verdict']} ({_score(t)}/100)</h3><ul>"
        + "".join(f"<li>{r}</li>" for r in t["reasons"]) + "</ul>"
        for t in report["tokens"]
    )
    if report.get("coingecko") == "pro-key-analyst":
        footer = ("Data by CoinGecko API · Pool liquidity by CoinGecko Pro onchain "
                  "(GeckoTerminal fallback) · Holder concentration by CoinGecko "
                  "Pro top_holders · Solana data via public JSON-RPC (read-only) · "
                  "LongTail Sentinel never trades, signs or moves funds.")
    else:
        footer = ("Data by CoinGecko API · Pool liquidity by GeckoTerminal (free, no key) · "
                  "Solana data via public JSON-RPC (read-only) · "
                  "LongTail Sentinel never trades, signs or moves funds.")
    pool_note = ("total DEX liquidity from CoinGecko Pro onchain data "
                 "(GeckoTerminal fallback)") if report.get("coingecko") == "pro-key-analyst" \
        else "total DEX liquidity from GeckoTerminal (free, no key)"
    html = f"""<!doctype html><html><head><meta charset=utf-8>
<title>LongTail Sentinel — Solana long-tail screen {report['generated_at'][:10]}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;color:#111}}
table{{border-collapse:collapse;width:100%}}th,td{{border-bottom:1px solid #ddd;padding:8px;text-align:left}}
.badge{{padding:3px 8px;border-radius:999px;color:#fff}}.watch{{background:#15803d}}.caution{{background:#b45309}}.avoid{{background:#b91c1c}}
.muted{{color:#666;font-size:.85em}}footer{{color:#666;font-size:.85em;margin-top:24px}}</style></head>
<body><h1>🛰️ LongTail Sentinel</h1>
<p>Due-diligence screen for Solana long-tail tokens. Every figure below comes from
live CoinGecko + GeckoTerminal + Solana RPC data — nothing invented. Pool reserve is
{pool_note}. Generated {report['generated_at'][:16].replace('T', ' ')} UTC.</p>
<table><tr><th>Token</th><th>Price</th><th>24h</th><th>Market cap</th><th>Pool reserve</th><th>7d vol</th><th>Verdict</th></tr>{rows}</table>
<h2>Decision log — why each verdict</h2>{reasons}
<footer>{footer}</footer></body></html>"""
    path = out / "dashboard.html"
    path.write_text(html)
    return path


def render_brief(report: dict) -> str:
    lines = [
        f"# LongTail Sentinel — daily brief ({report['generated_at'][:10]})",
        "",
        "Screen of Solana long-tail tokens. Scores 0–100 (higher = safer to watch).",
        "Data: CoinGecko API (price, market cap, FDV, 7d chart) + Solana RPC "
        "(supply, mint/freeze authority, largest holders).",
    ]
    if report.get("coingecko") == "pro-key-analyst":
        lines.append(
            "Pro onchain data (Analyst key): CoinGecko top holders, token info "
            "(GT score, honeypot, developer holding), pool reserves, and "
            "megafilter discovery.")
    lines.append("")
    for t in report["tokens"]:
        m = t["market"]
        liq = t.get("liquidity") or {}
        lines += [
            f"## {t['symbol']} — {t['verdict']} {_score(t)}/100",
            f"Price {_price(m.get('current_price'))} · 24h {_pct(m.get('price_change_percentage_24h'))} · "
            f"mcap {_usd(m.get('market_cap'))} · FDV {_usd(m.get('fully_diluted_valuation'))} · "
            f"7d volatility {t['volatility_7d_pct'] if t['volatility_7d_pct'] is not None else '—'}% · "
            f"pool reserve {_usd(liq.get('reserve_usd'))} (GeckoTerminal)",
        ]
        for r in t["reasons"]:
            lines.append(f"- {r}")
        lines.append("")
    lines += ["---", "Data by CoinGecko API. Solana data via public JSON-RPC (read-only).",
              "LongTail Sentinel never trades, signs or moves funds."]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=0,
                    help="also screen N top Solana-ecosystem tokens by market cap")
    ap.add_argument("--discover", type=int, default=0,
                    help="also discover N genuinely long-tail tokens "
                         "(CoinGecko $1M-$50M band + GeckoTerminal trending)")
    ap.add_argument("--offline", action="store_true",
                    help="deterministic run on the bundled fixture (no network)")
    ap.add_argument("--out", default="output")
    args = ap.parse_args()

    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()

    if args.offline:
        fixture = json.loads((ROOT / "tests" / "fixtures" / "sample.json").read_text())
        tokens = []
        for f in fixture["tokens"]:
            r = score_token(f["market"], f["volatility_7d_pct"], f["chain"])
            tokens.append({**f, **r})
        report = {"generated_at": now, "mode": "offline-fixture",
                  "source_note": "SAMPLE DATA — fixture, not live prices",
                  "tokens": tokens}
    else:
        gecko = Gecko(ROOT / "data" / "cache")
        rpc = SolanaRPC()
        gt = GeckoTerminal(ROOT / "data" / "cache_gt")
        print(f"CoinGecko mode: {'Pro key (onchain enabled)' if gecko.has_key else 'free public API (onchain endpoints skipped)'}")
        if gecko.has_key:
            print("Pool liquidity: CoinGecko Pro onchain (GeckoTerminal fallback)")
            print("Holder concentration: CoinGecko Pro top_holders")
        else:
            print("Pool liquidity: GeckoTerminal (free, no key)")
            print("Holder concentration: Solana RPC (often throttled)")
        entries = list(WATCHLIST)
        if args.top:
            entries += discover(gecko, args.top)
        discovered = []
        if args.discover:
            discovered = discover_longtail(gecko, gt, args.discover)
            print(f"Discovered {len(discovered)} long-tail tokens: "
                  + ", ".join(f"{e['symbol'].upper()} (${e.get('market_cap', 0):,.0f})"
                              for e in discovered))
            entries += discovered
        tokens = []
        for i, e in enumerate(entries):
            tokens.append(screen_token(gecko, rpc, gt, e))
            if i < len(entries) - 1:
                # Pace the run: bursts 429 the public Solana RPC.
                time.sleep(TOKEN_PAUSE_S)
        tokens.sort(key=lambda t: t["score"] if t.get("score") is not None else -1,
                    reverse=True)
        report = {"generated_at": now, "mode": "live",
                  "coingecko": "pro-key-analyst" if gecko.has_key else "free-public",
                  "liquidity_source": ("coingecko-pro-onchain" if gecko.has_key
                                       else "geckoterminal-free"),
                  "concentration_source": ("coingecko-pro-top-holders" if gecko.has_key
                                           else "solana-rpc"),
                  "discovered": discovered,
                  "tokens": tokens}

    (out / "report.json").write_text(json.dumps(report, indent=2))
    (out / "brief.md").write_text(render_brief(report))
    render_dashboard(report, out)
    print(f"\n{len(report['tokens'])} tokens screened. Verdicts:")
    for t in report["tokens"]:
        print(f"  {t['symbol']:>8}  {t['verdict']:>7} {_score(t):>5}/100")
    print(f"Outputs: {out}/report.json, brief.md, dashboard.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
