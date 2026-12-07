import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from recon.benchmark import cases
from recon.benchmark.recbench import open_truth, open_visible
from tests.fixture_recbench import write_fixture
from tests.helpers import ledger, line

# words that only appear in RecBench's answer and label tables
ANSWER_WORDS = ["match_type", "is_matchable", "amb_group", "dup_group", "relation", "role",
                "gold", "truth", "difficulty", "rival"]


class PoolTests(unittest.TestCase):
    def test_partial_suffix_is_removed_from_reference(self):
        self.assertEqual(cases.base_reference("ch_56ec34883855e382-2"), "ch_56ec34883855e382")
        self.assertEqual(cases.base_reference("PP-611981bdaacc58bb"), "PP-611981bdaacc58bb")

    def test_pool_keeps_consistent_lines_and_pads_with_decoys(self):
        txn = ledger()
        decoys = [line(f"L9{n}", gross=10000 + n * 10, ref=f"ch_other{n}", merchant_ref=f"ORD-9{n}")
                  for n in range(1, 10)]
        pool = cases.select_pool(txn, decoys + [line("L5")])
        self.assertEqual(len(pool), cases.POOL_SIZE)
        self.assertIn("L5", [candidate.line_id for candidate in pool])
        # the closest decoys are chosen
        self.assertIn("L91", [candidate.line_id for candidate in pool])
        self.assertNotIn("L99", [candidate.line_id for candidate in pool])

    def test_pool_order_does_not_depend_on_input_order(self):
        txn = ledger()
        lines = [line("L5"), line("L2", gross=9000, ref="ch_x", merchant_ref="ORD-x"),
                 line("L7", gross=11000, ref="ch_y", merchant_ref="ORD-y")]
        forward = [c.line_id for c in cases.select_pool(txn, lines)]
        backward = [c.line_id for c in cases.select_pool(txn, list(reversed(lines)))]
        self.assertEqual(forward, backward)
        self.assertEqual(forward, sorted(forward))

    def test_unlinked_split_capture_pieces_are_kept(self):
        # the ledger has no processor reference, so the pieces cannot be linked to it
        txn = ledger(processor_ref=None, order_id=None)
        pieces = [line("L1", gross=4000, ref="ch_bbbb-1", merchant_ref=None),
                  line("L2", gross=6000, ref="ch_bbbb-2", merchant_ref=None)]
        decoys = [line(f"L9{n}", gross=10000 + n, ref=f"ch_other{n}", merchant_ref=f"ORD-9{n}")
                  for n in range(1, 10)]
        kept = [c.line_id for c in cases.select_pool(txn, decoys + pieces)]
        self.assertIn("L1", kept)
        self.assertIn("L2", kept)


class BuildTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        write_fixture(self.root)
        self.visible, self.truth = open_visible(self.root), open_truth(self.root)

    def test_case_offers_the_true_line_and_shows_its_other_claimant(self):
        case = cases.build_case(self.visible, "c0001", "T1")
        offered = [candidate["locator"] for candidate in case["candidates"]]
        self.assertEqual(offered, ["settlement_lines:L1", "settlement_lines:L3"])
        # L3 is close in amount, and T3 is the ledger transaction it really belongs to
        claimed_by = [other["txn_id"] for other in case["claimants"]["settlement_lines:L3"]]
        self.assertEqual(claimed_by, ["T3"])

    def test_case_file_contains_no_answer_fields(self):
        text = json.dumps(cases.build_case(self.visible, "c0001", "T1"))
        for word in ANSWER_WORDS:
            self.assertNotIn(word, text)

    def test_gold_answers(self):
        self.assertEqual(cases.gold_answer(self.truth, "T1", "exact"),
                         {"gold_action": "match", "gold_ids": ["settlement_lines:L1"], "rival_ids": []})
        self.assertEqual(cases.gold_answer(self.truth, "T2", "unmatched")["gold_action"], "no_match")

    def test_same_seed_gives_identical_sets(self):
        spec = {"stratified": {"exact": 2, "unmatched": 1}}
        picked = [cases.sample_targets(self.visible, self.truth, spec, seed=7) for _ in range(2)]
        self.assertEqual(picked[0], picked[1])
        self.assertEqual(sorted(picked[0]), [("T1", "exact"), ("T2", "unmatched"), ("T3", "exact")])

    def test_test_period_is_never_sampled(self):
        self.visible.execute("update ledger set created_date = date '2025-10-02' where txn_id = 'T1'")
        picked = cases.sample_targets(self.visible, self.truth, {"stratified": {"exact": 5}}, seed=7)
        self.assertEqual(picked, [("T3", "exact")])


if __name__ == "__main__":
    unittest.main()
