import json
import tempfile
import unittest
from pathlib import Path

from recon.benchmark.scoring import outcome, score, wilson_upper
from recon.benchmark.viewer import run_page
from recon.run import run
from tests.helpers import ledger, line, make_case


def answer(action, ids=(), reachable=True):
    return {"gold_action": action, "gold_ids": list(ids), "gold_reachable": reachable}


class OutcomeTests(unittest.TestCase):
    def test_outcomes(self):
        right = {"action": "match", "line_ids": ["settlement_lines:L1"]}
        wrong = {"action": "match", "line_ids": ["settlement_lines:L2"]}
        review = {"action": "review", "line_ids": []}
        gold = answer("match", ["settlement_lines:L1"])
        self.assertEqual(outcome(right, gold), "correct_auto")
        self.assertEqual(outcome(wrong, gold), "unsafe_auto")
        self.assertEqual(outcome(review, gold), "missed")
        self.assertEqual(outcome(review, answer("review")), "correct_review")
        # automating a case that needed a person is unsafe even if the line was right
        self.assertEqual(outcome(right, answer("review")), "unsafe_auto")
        # if the answer was never offered, review is the best any system could do
        self.assertEqual(outcome(review, answer("match", ["settlement_lines:L9"], reachable=False)),
                         "correct_review")

    def test_wilson_upper_bound(self):
        self.assertAlmostEqual(wilson_upper(0, 40), 0.0876, places=4)
        self.assertIsNone(wilson_upper(0, 0))


class RunAndScoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        cases, truth = self.root / "cases" / "tiny", self.root / "truth" / "tiny"
        cases.mkdir(parents=True)
        truth.mkdir(parents=True)
        decoy = line("L2", gross=12000, ref="ch_other", merchant_ref="ORD-9")
        examples = [
            (make_case(ledger(), [line("L1"), decoy], case_id="c0001"),
             answer("match", ["settlement_lines:L1"])),
            (make_case(ledger("T2", processor_ref=None), [line("L3", ref=None, merchant_ref=None)],
                       case_id="c0002"), answer("match", ["settlement_lines:L3"])),
        ]
        for case, gold in examples:
            (cases / f"{case['case_id']}.json").write_text(json.dumps(case))
            (truth / f"{case['case_id']}.json").write_text(
                json.dumps({"case_id": case["case_id"], "difficulty": "test", **gold}))
        self.run_dir = self.root / "runs" / "tiny-rules"
        run(cases, "rules", self.run_dir)
        self.truth, self.cases = truth, cases

    def test_run_is_scored_and_trails_verify(self):
        summary = score(self.run_dir, self.truth, self.cases)
        self.assertEqual(summary["overall"]["correct_auto"], 1)
        self.assertEqual(summary["overall"]["missed"], 1)
        self.assertEqual(summary["audit"]["chain_valid"], {"passed": 2, "applicable": 2})
        self.assertEqual(summary["audit"]["citations_retrieved"]["passed"], 2)
        self.assertEqual(summary["audit"]["decision_follows"]["passed"], 2)
        # no gate in this run, so there is no verdict to replay
        self.assertEqual(summary["audit"]["gate_replayed"]["applicable"], 0)

    def test_edited_trail_is_detected(self):
        trace = self.run_dir / "traces" / "c0001.jsonl"
        trace.write_text(trace.read_text().replace('"match"', '"review"'))
        self.assertEqual(score(self.run_dir, self.truth, self.cases)["audit"]["chain_valid"]["passed"], 1)

    def test_viewer_page_lists_every_case(self):
        summary = score(self.run_dir, self.truth, self.cases)
        (self.run_dir / "summary.json").write_text(json.dumps(summary))
        html, _ = run_page(self.run_dir, self.cases, self.truth)
        self.assertIn("c0001", html)
        self.assertIn("c0002", html)

    def test_existing_run_folder_is_not_overwritten(self):
        with self.assertRaises(FileExistsError):
            run(self.root / "cases" / "tiny", "rules", self.run_dir)


if __name__ == "__main__":
    unittest.main()
