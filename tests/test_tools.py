import json
import tempfile
import unittest
from pathlib import Path

from recon.core import verify_audit
from recon.tools import CaseTools, ToolError
from tests.helpers import ledger, line, make_case


class ToolTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.audit = Path(folder.name) / "c0001.jsonl"
        rival = line("L2", gross=10000, ref="ch_other", merchant_ref="ORD-9")
        self.case = make_case(ledger(), [line("L1"), rival], {"L2": [ledger("T9", processor_ref="ch_other")]})
        self.tools = CaseTools(self.case, self.audit)

    def events(self) -> list[dict]:
        return [json.loads(row) for row in self.audit.read_text().splitlines()]

    def test_every_call_is_written_to_a_valid_audit_chain(self):
        self.tools.find_candidates()
        self.tools.get_record("settlement_lines:L1")
        self.tools.compare_records("ledger:T1", "settlement_lines:L1")
        self.assertEqual([e["event_type"] for e in self.events()],
                         ["case_opened", "tool_called", "tool_called", "tool_called"])
        self.assertTrue(verify_audit(self.audit))
        self.assertEqual(self.tools.calls, 3)

    def test_comparison_result_is_logged_in_full(self):
        result = self.tools.compare_records("ledger:T1", "settlement_lines:L1")
        self.assertEqual(self.events()[-1]["data"]["result"], result)

    def test_line_lookup_shows_other_claimants(self):
        result = self.tools.get_record("settlement_lines:L2")
        self.assertEqual([o["txn_id"] for o in result["other_claimants"]], ["T9"])
        self.assertIn("ledger:T9", self.tools.retrieved)

    def test_record_outside_the_case_is_refused_and_logged(self):
        with self.assertRaises(ToolError):
            self.tools.get_record("settlement_lines:L404")
        self.assertIn("error", self.events()[-1]["data"]["result"])

    def test_two_ledger_records_cannot_be_compared(self):
        with self.assertRaises(ToolError):
            self.tools.compare_records("ledger:T1", "ledger:T9")

    def test_changing_a_returned_value_does_not_change_the_case(self):
        self.tools.find_candidates()[0]["gross_amount_minor"] = 1
        self.assertEqual(self.tools.find_candidates()[0]["gross_amount_minor"], 10000)

    def test_only_returned_records_count_as_retrieved(self):
        self.assertEqual(self.tools.retrieved, set())
        self.tools.find_candidates()
        self.assertEqual(self.tools.retrieved, {"settlement_lines:L1", "settlement_lines:L2"})


if __name__ == "__main__":
    unittest.main()
