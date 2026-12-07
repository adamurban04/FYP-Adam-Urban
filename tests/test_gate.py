import json
import tempfile
import unittest
from pathlib import Path

from recon import gate
from recon.run import decide
from tests.helpers import ledger, line, make_case

L = "settlement_lines:"


def proposal(action, *ids):
    return {"action": action, "line_ids": [L + i for i in ids], "reason": "test"}


class MatchGateTests(unittest.TestCase):
    def verdict(self, case, *ids, retrieved=None):
        offered = {c["locator"] for c in case["candidates"]}
        return gate.check(case, proposal("match", *ids), offered if retrieved is None else retrieved)

    def test_clear_match_is_allowed(self):
        decoy = line("L2", gross=12000, ref="ch_other", merchant_ref="ORD-9")
        verdict = self.verdict(make_case(ledger(), [line("L1"), decoy]), "L1")
        self.assertTrue(verdict["allowed"], verdict["failed"])
        self.assertIn(L + "L2", verdict["excluded_rivals"])

    def test_line_never_retrieved_is_refused(self):
        verdict = self.verdict(make_case(ledger(), [line("L1")]), "L1", retrieved=set())
        self.assertEqual(verdict["failed"], ["proposed_lines_retrieved"])

    def test_line_outside_the_case_is_refused(self):
        self.assertIn("proposed_lines_offered", self.verdict(make_case(ledger(), [line("L1")]), "L7")["failed"])

    def test_wrong_amount_is_refused(self):
        case = make_case(ledger(), [line("L1", gross=10050)])
        self.assertIn("amounts_reconcile", self.verdict(case, "L1")["failed"])

    def test_two_equally_weak_lines_go_to_review(self):
        # RecBench "ambiguous": same amount and date, no references at all
        target = ledger(processor_ref=None, order_id=None)
        weak = [line(i, ref=None, merchant_ref=None) for i in ["L1", "L2"]]
        self.assertIn("no_unexcluded_rival", self.verdict(make_case(target, weak), "L1")["failed"])

    def test_line_with_an_equal_other_claimant_goes_to_review(self):
        target = ledger(processor_ref=None, order_id=None)
        other = ledger("T2", processor_ref=None, order_id=None)
        case = make_case(target, [line("L1", ref=None, merchant_ref=None)], {"L1": [other]})
        self.assertIn("not_claimed_elsewhere", self.verdict(case, "L1")["failed"])

    def test_unpaid_copy_is_ruled_out_but_cannot_be_chosen(self):
        paid, copy = line("L1"), line("L2", payout_id=None)
        case = make_case(ledger(), [paid, copy])
        allowed = self.verdict(case, "L1")
        self.assertTrue(allowed["allowed"], allowed["failed"])
        self.assertEqual(allowed["excluded_rivals"][L + "L2"], "unpaid copy of a proposed line")
        self.assertFalse(self.verdict(case, "L2")["allowed"])

    def test_rival_that_belongs_to_another_transaction_is_ruled_out(self):
        target = ledger(processor_ref=None, order_id=None)
        rival = line("L2", ref="ch_owned", merchant_ref=None)
        owner = ledger("T2", processor_ref="ch_owned")
        case = make_case(target, [line("L1", ref=None, merchant_ref=None), rival], {"L2": [owner]})
        verdict = self.verdict(case, "L1")
        self.assertTrue(verdict["allowed"], verdict["failed"])
        self.assertEqual(verdict["excluded_rivals"][L + "L2"], "belongs more strongly to ledger:T2")

    def test_split_capture_must_add_up(self):
        parts = [line("L1", gross=4000, ref="ch_aaaa1111-1"), line("L2", gross=6000, ref="ch_aaaa1111-2")]
        self.assertTrue(self.verdict(make_case(ledger(), parts), "L1", "L2")["allowed"])
        self.assertIn("amounts_reconcile", self.verdict(make_case(ledger(), parts), "L1")["failed"])


class NoMatchGateTests(unittest.TestCase):
    def test_no_match_allowed_when_nothing_fits(self):
        decoy = line("L1", gross=12000, ref="ch_other", merchant_ref="ORD-9")
        self.assertTrue(gate.check(make_case(ledger(), [decoy]), proposal("no_match"), set())["allowed"])

    def test_no_match_refused_when_a_line_fits(self):
        verdict = gate.check(make_case(ledger(), [line("L1")]), proposal("no_match"), set())
        self.assertIn("no_consistent_candidate", verdict["failed"])

    def test_no_match_refused_when_unlinked_lines_add_up(self):
        # a split capture whose references are missing still adds up to the amount
        target = ledger(processor_ref=None, order_id=None)
        parts = [line("L1", gross=4000, ref=None, merchant_ref=None),
                 line("L2", gross=6000, ref=None, merchant_ref=None)]
        verdict = gate.check(make_case(target, parts), proposal("no_match"), set())
        self.assertEqual(verdict["failed"], ["no_unlinked_combination"])


class GatedRunTests(unittest.TestCase):
    def test_refused_proposal_becomes_review_and_is_logged(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        trace = Path(folder.name) / "trace.jsonl"
        target = ledger(processor_ref=None, order_id=None)
        case = make_case(target, [line(i, ref=None, merchant_ref=None) for i in ["L1", "L2"]])
        decision = decide("greedy+gate", case, trace)
        self.assertEqual(decision["action"], "review")
        events = [json.loads(row)["event_type"] for row in trace.read_text().splitlines()]
        self.assertEqual(events[-3:], ["proposal_made", "gate_checked", "decision_recorded"])


if __name__ == "__main__":
    unittest.main()
