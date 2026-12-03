"""Unit tests for the scoring engine — no network needed."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import filter_longtail, score_liquidity, score_token, volatility_7d  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
