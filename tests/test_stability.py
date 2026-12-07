import tempfile
import unittest
from pathlib import Path

from recon import stability
from recon.core import read_events, verify_audit
from recon.run import decide, parse_system
from recon.systems import greedy
from recon.tools import CaseTools
from tests.helpers import ledger, line, make_case

L = "settlement_lines:"


def ambiguous_case():
    # two lines with the same amount and date and no references: nothing separates them
    return make_case(ledger(), [line("L1", ref=None, merchant_ref=None),
                                line("L2", ref=None, merchant_ref=None)])


def clear_case():
    # L1 carries the processor reference, L2 fits on amount and date only
    return make_case(ledger(), [line("L1"), line("L2", ref=None, merchant_ref=None)])


class StabilityParts(unittest.TestCase):
    def test_closest_rival_is_the_best_other_fitting_line(self):
        far = line("L3", ref=None, merchant_ref=None, gross=10100, net=9800)
        case = make_case(ledger(), [line("L1"), line("L2", ref=None, merchant_ref=None), far])
        proposal = {"action": "match", "line_ids": [L + "L1"]}
        self.assertEqual(stability.closest_rival(case, proposal), L + "L2")

    def test_no_rival_when_nothing_else_fits(self):
        decoy = line("L2", gross=12000, ref="ch_other", merchant_ref="ORD-9")
        case = make_case(ledger(), [line("L1"), decoy])
        self.assertIsNone(stability.closest_rival(case, {"action": "match", "line_ids": [L + "L1"]}))

    def test_swap_exchanges_identities_and_keeps_content(self):
        case = clear_case()
        mapping, rival = stability.identity_mapping(case, {"action": "match", "line_ids": [L + "L1"]}, "swap")
        self.assertEqual(rival, L + "L2")
        changed = stability.relabel(case, mapping)
        by_id = {c["locator"]: c for c in changed["candidates"]}
        # the line now called L2 is the one with the processor reference
        self.assertEqual(by_id[L + "L2"]["processor_txn_ref"], "ch_aaaa1111")
        self.assertIsNone(by_id[L + "L1"]["processor_txn_ref"])

    def test_claimants_follow_their_line(self):
        twin = ledger("T2")
        case = make_case(ledger(), [line("L1"), line("L2", ref=None, merchant_ref=None)], {"L1": [twin]})
        changed = stability.relabel(case, {L + "L1": L + "L2", L + "L2": L + "L1"})
        self.assertEqual(len(changed["claimants"][L + "L2"]), 1)
        self.assertEqual(changed["claimants"][L + "L1"], [])

    def test_repeat_changes_nothing(self):
        case = clear_case()
        mapping, _ = stability.identity_mapping(case, {"action": "match", "line_ids": [L + "L1"]}, "repeat")
        self.assertEqual(stability.relabel(case, mapping)["candidates"], case["candidates"])


class StabilityCheck(unittest.TestCase):
    def trail(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return Path(folder.name) / "trace.jsonl"

    def check(self, case, kind):
        tools = CaseTools(case, self.trail())
        proposal = greedy(tools)
        return stability.check(greedy, case, proposal, kind, tools)

    def test_evidence_based_choice_survives_the_swap(self):
        self.assertTrue(self.check(clear_case(), "swap")["agrees"])

    def test_coin_flip_does_not_survive_the_swap(self):
        # greedy picks by position among tied lines, so after the swap it picks the other line
        self.assertFalse(self.check(ambiguous_case(), "swap")["agrees"])

    def test_deterministic_proposer_survives_a_repeat(self):
        self.assertTrue(self.check(ambiguous_case(), "repeat")["agrees"])


class RunnerWithControls(unittest.TestCase):
    def decide(self, system, case):
        trail = self.trail = Path(tempfile.mkdtemp()) / "trace.jsonl"
        return decide(system, case, trail)

    def test_swap_sends_the_coin_flip_to_review(self):
        result = self.decide("greedy+swap", ambiguous_case())
        self.assertEqual(result["action"], "review")
        self.assertIn("swap", result["reason"])
        self.assertFalse(result["stability"]["agrees"])

    def test_swap_keeps_the_clear_match(self):
        result = self.decide("greedy+swap", clear_case())
        self.assertEqual((result["action"], result["line_ids"]), ("match", [L + "L1"]))

    def test_trail_records_the_rerun_and_still_verifies(self):
        result = self.decide("greedy+swap+gate", clear_case())
        kinds = [event["event_type"] for event in read_events(self.trail)]
        self.assertIn("stability_checked", kinds)
        self.assertLess(kinds.index("stability_checked"), kinds.index("gate_checked"))
        self.assertTrue(verify_audit(self.trail, result["audit_head"]))

    def test_unknown_or_doubled_controls_are_refused(self):
        for bad in ["greedy+magic", "greedy+gate+gate", "greedy+swap+shuffle", "oracle"]:
            with self.assertRaises(ValueError):
                parse_system(bad)
