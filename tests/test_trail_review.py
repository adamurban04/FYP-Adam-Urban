import json
import tempfile
import unittest
from pathlib import Path

from recon.benchmark.trail_review import checklist, replay
from recon.core import read_events
from recon.run import decide
from tests.helpers import ledger, line, make_case

L = "settlement_lines:"


def clear_case():
    # L1 carries the processor reference; L2 fits on amount and date only
    return make_case(ledger(), [line("L1"), line("L2", ref=None, merchant_ref=None)])


def ambiguous_case():
    return make_case(ledger(), [line("L1", ref=None, merchant_ref=None),
                                line("L2", ref=None, merchant_ref=None)])


class TrailReviewTests(unittest.TestCase):
    def trail(self, system, case):
        path = Path(tempfile.mkdtemp()) / "trace.jsonl"
        decide(system, case, path)
        return read_events(path)

    def test_gate_verdict_replays_from_the_trail(self):
        events = self.trail("greedy+gate", clear_case())
        self.assertEqual(replay(clear_case(), events), {"gate_replayed": True, "decision_follows": True})

    def test_altered_verdict_does_not_replay(self):
        events = self.trail("greedy+gate", ambiguous_case())
        for event in events:
            if event["event_type"] == "gate_checked":
                event["data"]["allowed"] = True
        result = replay(ambiguous_case(), events)
        self.assertFalse(result["gate_replayed"])
        # the gate refused, yet the trail now says allowed: the recorded review no longer follows
        self.assertFalse(result["decision_follows"])

    def test_decision_must_follow_from_the_steps(self):
        events = json.loads(json.dumps(self.trail("greedy+gate", ambiguous_case())))
        for event in events:
            if event["event_type"] == "decision_recorded":
                event["data"].update(action="match", line_ids=[L + "L1"])
        self.assertFalse(replay(ambiguous_case(), events)["decision_follows"])

    def test_gated_match_explains_its_rivals(self):
        items = checklist(self.trail("greedy+gate", clear_case()))
        self.assertEqual(items, {"reason_stated": True, "evidence_logged": True,
                                 "rivals_ruled_out": True, "understandable": True})

    def test_ungated_match_leaves_a_rival_unexplained(self):
        items = checklist(self.trail("greedy", clear_case()))
        self.assertFalse(items["rivals_ruled_out"])
        self.assertFalse(items["understandable"])

    def test_empty_search_counts_as_evidence_for_no_match(self):
        items = checklist(self.trail("greedy+gate", make_case(ledger(), [])))
        self.assertTrue(items["evidence_logged"])

    def test_rival_check_does_not_apply_to_review(self):
        items = checklist(self.trail("greedy+gate", ambiguous_case()))
        self.assertIsNone(items["rivals_ruled_out"])
        self.assertTrue(items["understandable"])
