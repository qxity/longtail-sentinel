"""Unit tests for the scoring engine — no network needed."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import (filter_longtail, parse_megafilter_pools, parse_token_info,
                  parse_top_holders, score_liquidity, score_token,
                  volatility_7d)  # noqa: E402


def load_fixture():
    return json.loads(
        (Path(__file__).parent / "fixtures" / "sample.json").read_text()
    )


class TestScoring(unittest.TestCase):
    def test_safe_token_scores_watch(self):
        t = load_fixture()["tokens"][0]
        r = score_token(t["market"], t["volatility_7d_pct"], t["chain"])
        self.assertEqual(r["verdict"], "WATCH")
        self.assertGreaterEqual(r["score"], 70)

    def test_risky_token_scores_avoid(self):
        t = load_fixture()["tokens"][1]
        r = score_token(t["market"], t["volatility_7d_pct"], t["chain"])
        self.assertEqual(r["verdict"], "AVOID")
        self.assertLess(r["score"], 45)

    def test_score_is_deterministic(self):
        t = load_fixture()["tokens"][0]
        a = score_token(t["market"], t["volatility_7d_pct"], t["chain"])
        b = score_token(t["market"], t["volatility_7d_pct"], t["chain"])
        self.assertEqual(a, b)

    def test_score_bounded(self):
        t = load_fixture()["tokens"][1]
        r = score_token(t["market"], t["volatility_7d_pct"], t["chain"])
        self.assertTrue(0 <= r["score"] <= 100)

    def test_volatility_flat_series(self):
        prices = [[i, 10.0] for i in range(7)]
        self.assertEqual(volatility_7d(prices), 0.0)

    def test_volatility_needs_data(self):
        self.assertIsNone(volatility_7d([]))
        self.assertIsNone(volatility_7d([[0, 1.0]]))

    def test_liquidity_deep_reserves_score_high(self):
        s, _ = score_liquidity({"reserve_usd": 1_200_000, "volume_24h_usd": 300_000})
        self.assertEqual(s, 90.0)

    def test_liquidity_thin_reserves_score_low(self):
        s, reasons = score_liquidity({"reserve_usd": 4_000, "volume_24h_usd": 1_000})
        self.assertLessEqual(s, 20.0)
        self.assertTrue(any("thin" in r for r in reasons))

    def test_liquidity_rotation_penalty(self):
        s, reasons = score_liquidity({"reserve_usd": 100_000, "volume_24h_usd": 900_000})
        self.assertEqual(s, 60.0)  # 70 base - 10 rotation penalty
        self.assertTrue(any("rotation" in r for r in reasons))

    def test_liquidity_unknown_is_neutral(self):
        s, reasons = score_liquidity(None)
        self.assertEqual(s, 50.0)
        self.assertTrue(any("unknown" in r for r in reasons))

    def test_liquidity_changes_score(self):
        t = load_fixture()["tokens"][0]
        base = score_token(t["market"], t["volatility_7d_pct"], t["chain"])
        deep = score_token(t["market"], t["volatility_7d_pct"], t["chain"],
                           {"reserve_usd": 2_000_000, "volume_24h_usd": 100_000})
        thin = score_token(t["market"], t["volatility_7d_pct"], t["chain"],
                           {"reserve_usd": 3_000, "volume_24h_usd": 500})
        self.assertGreater(deep["score"], base["score"])
        self.assertGreater(base["score"], thin["score"])
        self.assertIn("liquidity", deep["components"])

    def test_filter_longtail_keeps_small_caps_with_volume(self):
        rows = [
            {"id": "a", "symbol": "a", "name": "A", "market_cap": 5_000_000, "total_volume": 500_000},
            {"id": "b", "symbol": "b", "name": "B", "market_cap": 500_000, "total_volume": 500_000},
            {"id": "c", "symbol": "c", "name": "C", "market_cap": 5_000_000, "total_volume": 10_000},
            {"id": "d", "symbol": "d", "name": "D", "market_cap": 500_000_000, "total_volume": 5_000_000},
            {"id": "ondo-tokenized", "symbol": "ondo", "name": "Ondo", "market_cap": 5_000_000, "total_volume": 500_000},
            {"id": "e", "symbol": "usdc", "name": "USDC", "market_cap": 5_000_000, "total_volume": 500_000},
        ]
        out = filter_longtail(rows)
        self.assertEqual([o["id"] for o in out], ["a"])

    # -- CoinGecko Pro/Analyst parsers (verified live 3 Dec 2026) --
    def test_parse_top_holders_zerebro(self):
        attrs = {"holders": [
            {"rank": 1, "address": "A", "label": None, "amount": "459999980.0",
             "percentage": "46.0025", "value": "9632701.71"},
            {"rank": 2, "address": "B", "label": None, "amount": "62289034.07",
             "percentage": "6.2292", "value": "1304373.29"},
            {"rank": 3, "address": "C", "label": "LP", "amount": "49938759.47",
             "percentage": "4.9941", "value": "1045750.42"},
            {"rank": 4, "address": "D", "label": None, "amount": "31441170.15",
             "percentage": "3.1443", "value": "658398.75"},
            {"rank": 5, "address": "E", "label": None, "amount": "29347573.91",
             "percentage": "2.9349", "value": "614557.47"},
        ]}
        out = parse_top_holders(attrs)
        self.assertEqual(out["top_holder_pct"], 46.0)
        self.assertAlmostEqual(out["top5_share_pct"], 63.3, places=1)
        self.assertIsNone(out["top_holder_label"])

    def test_parse_top_holders_empty_is_none(self):
        self.assertIsNone(parse_top_holders(None))
        self.assertIsNone(parse_top_holders({"holders": []}))

    def test_parse_token_info(self):
        attrs = {"gt_score": 89.19, "is_honeypot": "unknown",
                 "mint_authority": "no", "freeze_authority": "no",
                 "developer_holding_percentage": "0.0",
                 "coingecko_coin_id": "zerebro",
                 "holders": {"count": 52152,
                             "distribution_percentage": {"top_10": "74.7566"}}}
        out = parse_token_info(attrs)
        self.assertEqual(out["gt_score"], 89.19)
        self.assertEqual(out["mint_authority_pro"], "no")
        self.assertEqual(out["holders_top10_pct"], "74.7566")
        self.assertEqual(out["developer_holding_pct"], 0.0)

    def test_parse_token_info_empty_is_none(self):
        self.assertIsNone(parse_token_info(None))
        self.assertIsNone(parse_token_info({}))

    def test_parse_megafilter_pools(self):
        rows = [{"id": "solana_abc", "type": "pool",
                 "attributes": {"name": "QI / SOL", "fdv_usd": "1393545.5",
                                "reserve_in_usd": "134087.8",
                                "volume_usd": {"h24": "50000"},
                                "dex_id": "raydium"},
                 "relationships": {"base_token": {"data": {"id": "solana_MINT123",
                                                           "type": "token"}}}},
                {"id": "solana_nope", "type": "pool", "attributes": {},
                 "relationships": {}}]
        out = parse_megafilter_pools(rows)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["mint"], "MINT123")
        self.assertEqual(out[0]["fdv_usd"], "1393545.5")
        self.assertEqual(out[0]["volume_24h_usd"], 50000.0)

    def test_concentration_now_differentiates(self):
        # Same token, unknown concentration vs a real 46% top holder
        # (ZEREBRO, Pro top_holders, 3 Dec 2026): the real figure must
        # score strictly lower, with concentration at 20, not neutral 50.
        t = load_fixture()["tokens"][0]
        unknown = score_token(t["market"], t["volatility_7d_pct"],
                              {**t["chain"], "top_holder_pct": None,
                               "top5_share_pct": None})
        concentrated = score_token(t["market"], t["volatility_7d_pct"],
                                   {**t["chain"], "top_holder_pct": 46.0,
                                    "top5_share_pct": 63.3})
        self.assertEqual(unknown["components"]["concentration"], 50.0)
        self.assertEqual(concentrated["components"]["concentration"], 20.0)
        self.assertLess(concentrated["score"], unknown["score"])
        self.assertTrue(any("46.0%" in r for r in concentrated["reasons"]))
        self.assertTrue(any("top 5 holders own 63.3%" in r
                            for r in concentrated["reasons"]))

    def test_honeypot_flag_penalises_mint_safety(self):
        t = load_fixture()["tokens"][0]
        clean = score_token(t["market"], t["volatility_7d_pct"], t["chain"])
        flagged = score_token(t["market"], t["volatility_7d_pct"],
                              {**t["chain"], "honeypot": "yes"})
        self.assertLess(flagged["components"]["mint_safety"],
                        clean["components"]["mint_safety"])
        self.assertTrue(any("honeypot" in r for r in flagged["reasons"]))


if __name__ == "__main__":
    unittest.main()
