import importlib.util
import json
import unittest

from pwo.bit_screen import screen
from pwo.common import Stop


def example():
    # A specialist is perfect on the small stratum and uninformative elsewhere.
    # A generalist has 75% accuracy in both strata. Both classes are balanced.
    return [[[0, block, y, int(i >= 4), int(i >= 4), y if i < 4 else 0, y ^ int(i % 4 == 0)]
             for block in range(start, start + 6) for y in range(2) for i in range(20)]
            for start in (0, 10)]


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("scipy"),
                     "Optional one-bit screening dependencies")
class TestBitScreen(unittest.TestCase):
    def test_fixed_question_separation_and_json(self):
        result = screen(example(), .2)
        self.assertLess(len(json.dumps(result, allow_nan=False).encode()), 20_000)
        m = result["metrics"]
        self.assertAlmostEqual(m["gain_ar"], .05)
        self.assertAlmostEqual(m["gain_j"], .05)
        self.assertAlmostEqual(m["mean_delta"], -.1)
        self.assertAlmostEqual(m["worst_a"], .4)
        details = result["details"]
        self.assertEqual(details["ties"]["full"], [1])
        self.assertEqual(details["evaluation"]["A"]["bit"], 0)
        self.assertEqual(details["evaluation"]["AR"]["bit"], 1)
        for policy in details["evaluation"].values():
            self.assertTrue(policy["guard_pass"])
            self.assertAlmostEqual(policy["rate"], .2)
        bootstrap = details["sensitivity"]
        self.assertEqual(bootstrap["draws"], bootstrap["valid_all_classes"])
        for edge in bootstrap["p025_p975"]["gain_ar"]:
            self.assertAlmostEqual(edge, .05)

    def test_full_tie_refits_every_winner(self):
        data = example()
        for rows in data:
            for i, row in enumerate(rows):
                # A 60% generalist ties the specialist at full purchase. Put it first.
                row[5:] = [row[2] ^ int(i % 20 in (0, 1, 4, 5, 6, 7, 8, 9)), row[5]]
        r = screen(data, .2)
        self.assertEqual(r["details"]["ties"]["full"], [0, 1])
        self.assertTrue(r["details"]["ties"]["heldout_ar"])
        self.assertEqual(r["details"]["evaluation"]["AR"]["bit"], 1)
        self.assertAlmostEqual(r["metrics"]["gain_ar"], 0)
        self.assertGreater(r["metrics"]["gain_j"], .07)

    def test_rebalance_and_guard_failure_without_reselection(self):
        dev, test = example()
        for row in test:
            row[3:6] = [0, 0, 1 - row[2]]
        r = screen([dev, test], .2)
        a = r["details"]["evaluation"]["A"]
        self.assertEqual(a["bit"], 0)
        self.assertAlmostEqual(a["initial_rate"], 1)
        self.assertAlmostEqual(a["rate"], .2)
        self.assertFalse(a["guard_pass"])
        self.assertGreater(r["metrics"]["mean_delta"], .01)
        self.assertLess(r["metrics"]["gain_ar"], 0)
        for row in test:
            row[3:5] = [1, 1]
        a = screen([dev, test], .2)["details"]["evaluation"]["A"]
        self.assertAlmostEqual(a["initial_rate"], 0)
        self.assertAlmostEqual(a["rate"], .2)

    def test_guard_binds_with_natural_prevalence(self):
        data = [[[0, block, int(i == 0), 0, 0, j % 2, j // 2]
                 for block in range(start, start + 3) for i in range(10) for j in range(4)]
                for start in (0, 10)]
        r = screen(data, .4)
        self.assertAlmostEqual(r["metrics"]["worst_a"], .9875)
        self.assertAlmostEqual(r["metrics"]["mean_delta"], .01)
        self.assertTrue(r["details"]["evaluation"]["A"]["guard_pass"])

    def test_maximum_action_and_question_counts(self):
        data = [[[0, block, i % 6, i, i % 6, *((i >> (j % 5)) & 1 for j in range(8))]
                 for block in range(start, start + 3) for i in range(32)] for start in (0, 10)]
        r = screen(data, .32)
        self.assertEqual(r["details"]["ties"]["full"], list(range(8)))
        self.assertAlmostEqual(r["metrics"]["worst_a"], 0)
        self.assertTrue(r["details"]["heldout_guard_pass"])

    def test_budget_endpoints_and_unsupported_state(self):
        for budget in (0, 1):
            r = screen(example(), budget)
            self.assertTrue(r["details"]["ties"]["heldout_ar"])
            self.assertTrue(r["details"]["ties"]["heldout_j"])
        dev, test = example()
        for row in test:
            row[3:5] = [31, 1]
        r = screen([dev, test], .2)
        self.assertAlmostEqual(r["metrics"]["mean_delta"], 0)
        self.assertAlmostEqual(r["metrics"]["worst_a"], 1)

    def test_partial_bootstrap_support_and_repeatability(self):
        dev, test = example()
        for row in test:
            row[1] = 10 + row[2]
        r = screen([dev, test], .2)
        s = r["details"]["sensitivity"]
        self.assertEqual(s["blocks"], 2)
        self.assertTrue(100 <= s["valid_all_classes"] < s["draws"])
        self.assertEqual(r, screen([dev, test], .2))

    def test_invalid_table_or_budget(self):
        for budget in (-.1, 1.1, float("nan"), True):
            with self.assertRaises(Stop):
                screen(example(), budget)
        for col, value in [(0, 1), (1, 0), (2, 10**10), (3, 32), (4, 1), (5, -1),
                           (5, 2), (6, .0), (6, False)]:
            data = example()
            data[1][0][col] = value
            with self.subTest(col=col, value=value), self.assertRaises(Stop):
                screen(data, .2)
        dev, test = example()
        with self.assertRaises(Stop):
            screen([dev, [r for r in test if r[2]]], .2)
        with self.assertRaises(Stop):
            screen([[row + [0] * 7 for row in rows] for rows in [dev, test]], .2)
