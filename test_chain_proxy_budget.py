import unittest

from chain_proxy_budget import parse_hops, summarise

SAMPLE = """
# name rtt mbps jitter
entry-hk   38    420    3
relay-sg   71    180    6
exit-home  145   55     12
"""


class ParseTests(unittest.TestCase):
    def test_parses_sample(self):
        hops = parse_hops(SAMPLE)
        self.assertEqual([h.name for h in hops], ["entry-hk", "relay-sg", "exit-home"])
        self.assertEqual(hops[2].jitter_ms, 12)

    def test_rejects_bad_line(self):
        with self.assertRaises(ValueError):
            parse_hops("only-a-name\n")

    def test_rejects_non_positive_mbps(self):
        with self.assertRaises(ValueError):
            parse_hops("hop 10 0\n")


class SummaryTests(unittest.TestCase):
    def test_totals_and_bottleneck(self):
        report = summarise(parse_hops(SAMPLE), target_rtt=200)
        self.assertEqual(report["total_rtt_ms"], 254)
        self.assertEqual(report["bottleneck"]["name"], "exit-home")
        self.assertEqual(report["slowest_hop"]["name"], "exit-home")
        self.assertFalse(report["within_target"])
        self.assertEqual(report["over_budget_ms"], 54)

    def test_jitter_quadrature(self):
        report = summarise(parse_hops("a 10 100 3\nb 10 100 4\n"))
        self.assertEqual(report["estimated_jitter_ms"], 5.0)


if __name__ == "__main__":
    unittest.main()
