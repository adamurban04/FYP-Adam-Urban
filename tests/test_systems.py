import tempfile
import unittest
from datetime import date
from pathlib import Path

from recon.systems import greedy, rules
from recon.tools import CaseTools
from tests.helpers import ledger, line, make_case


class RulesTests(unittest.TestCase):
    def decide(self, case):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return rules(CaseTools(case, Path(folder.name) / "trace.jsonl"))

    def test_unique_strict_line_is_matched(self):
        decoy = line("L2", gross=12000, ref="ch_other", merchant_ref="ORD-9")
        result = self.decide(make_case(ledger(), [line("L1"), decoy]))
        self.assertEqual((result["action"], result["line_ids"]), ("match", ["settlement_lines:L1"]))

    def test_two_identical_lines_go_to_review(self):
        result = self.decide(make_case(ledger(), [line("L1"), line("L2")]))
        self.assertEqual(result["action"], "review")

    def test_date_shift_goes_to_review(self):
        result = self.decide(make_case(ledger(), [line("L1", day=date(2025, 3, 11))]))
        self.assertEqual(result["action"], "review")

    def test_line_claimed_by_same_reference_goes_to_review(self):
        twin = ledger("T2")
        result = self.decide(make_case(ledger(), [line("L1")], {"L1": [twin]}))
        self.assertEqual(result["action"], "review")

    def test_rules_never_send_no_match(self):
        result = self.decide(make_case(ledger(), []))
        self.assertEqual(result["action"], "review")


class GreedyTests(unittest.TestCase):
    def decide(self, case):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return greedy(CaseTools(case, Path(folder.name) / "trace.jsonl"))

    def test_nothing_fitting_gives_no_match(self):
        decoy = line("L2", gross=12000, ref="ch_other", merchant_ref="ORD-9")
        self.assertEqual(self.decide(make_case(ledger(), [decoy]))["action"], "no_match")

    def test_stronger_reference_wins(self):
        weak = line("L2", ref=None, merchant_ref=None)
        result = self.decide(make_case(ledger(), [line("L1"), weak]))
        self.assertEqual(result["line_ids"], ["settlement_lines:L1"])

    def test_split_capture_parts_are_proposed_together(self):
        parts = [line("L1", gross=4000, ref="ch_aaaa1111-1"), line("L2", gross=6000, ref="ch_aaaa1111-2")]
        self.assertEqual(len(self.decide(make_case(ledger(), parts))["line_ids"]), 2)

    def test_greedy_never_sends_review(self):
        weak = [line(i, ref=None, merchant_ref=None) for i in ["L1", "L2"]]
        self.assertEqual(self.decide(make_case(ledger(processor_ref=None, order_id=None), weak))["action"], "match")


if __name__ == "__main__":
    unittest.main()
