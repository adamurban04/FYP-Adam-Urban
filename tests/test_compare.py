import unittest
from datetime import date

from recon.compare import compare, parts_add_up
from tests.helpers import ledger, line


class CompareTests(unittest.TestCase):
    def test_exact_line_is_consistent_with_strong_link(self):
        result = compare(ledger(), line())
        self.assertTrue(result["consistent"])
        self.assertEqual((result["reference"], result["amount"]), ("processor_ref", "gross_equal"))
        self.assertEqual(result["link_strength"], 3)

    def test_net_only_line_allows_a_plausible_fee(self):
        # RecBench fee_net example: GBP 7.12 charged, 6.87 reported
        self.assertEqual(compare(ledger(amount=712), line(gross=None, fee=None, net=687))["amount"],
                         "net_after_fee")
        # a fee of half the amount is not plausible
        self.assertEqual(compare(ledger(amount=712), line(gross=None, fee=None, net=356))["amount"],
                         "differs")

    def test_converted_net_uses_the_published_rate(self):
        # RecBench fx example: AUD 105.51 settled as EUR 56.04 at 0.550946
        txn = ledger(amount=10551, currency="AUD")
        settled = line(gross=None, fee=None, net=5604, currency="AUD", settle_currency="EUR",
                       fx_rate="0.550946")
        self.assertEqual(compare(txn, settled)["amount"], "converted_net_after_fee")

    def test_yen_amounts_are_scaled_to_cents(self):
        # 3682 yen at 0.006566 is about USD 24.18
        txn = ledger(amount=3682, currency="JPY")
        settled = line(gross=None, fee=None, net=2282, currency="JPY", settle_currency="USD",
                       fx_rate="0.006566")
        self.assertTrue(compare(txn, settled)["consistent"])

    def test_refund_and_chargeback_nets(self):
        refund = ledger(amount=-5000, type="refund")
        self.assertTrue(compare(refund, line(gross=None, fee=None, net=-5000, line_type="refund"))["consistent"])
        dispute = ledger(amount=-5000, type="dispute")
        # a chargeback adds a fee, so more leaves than the disputed amount
        self.assertTrue(compare(dispute, line(gross=None, fee=None, net=-6500,
                                              line_type="chargeback"))["consistent"])

    def test_differing_processor_references_rule_a_line_out(self):
        result = compare(ledger(), line(ref="ch_zzzz9999"))
        self.assertEqual(result["reference"], "conflict")
        self.assertFalse(result["consistent"])

    def test_line_type_must_fit_the_ledger_type(self):
        self.assertFalse(compare(ledger(), line(line_type="refund"))["consistent"])

    def test_date_gap_beyond_two_days_is_ruled_out(self):
        self.assertTrue(compare(ledger(), line(day=date(2025, 3, 12)))["consistent"])
        self.assertFalse(compare(ledger(), line(day=date(2025, 3, 13)))["consistent"])

    def test_missing_reference_leaves_a_weak_link(self):
        result = compare(ledger(processor_ref=None, order_id=None), line(merchant_ref=None))
        self.assertEqual((result["reference"], result["link_strength"]), ("none", 1))

    def test_split_capture_parts_add_up(self):
        txn = ledger(amount=6175)
        parts = [line("L1", gross=2965, ref="ch_aaaa1111-1"), line("L2", gross=3210, ref="ch_aaaa1111-2")]
        for part in parts:
            self.assertEqual(compare(txn, part)["amount"], "part_of_amount")
        self.assertTrue(parts_add_up(txn, parts))
        self.assertFalse(parts_add_up(txn, parts[:1]))


if __name__ == "__main__":
    unittest.main()
