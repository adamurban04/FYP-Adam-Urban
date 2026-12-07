import tempfile
import unittest
from datetime import date
from pathlib import Path

from recon.benchmark.recbench import open_truth, open_visible, rows
from tests.fixture_recbench import write_fixture


def table_names(con) -> set:
    return {row["table_name"] for row in rows(con, "select table_name from information_schema.tables")}


class RecbenchTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        write_fixture(self.root)

    def test_visible_database_has_no_answer_tables(self):
        self.assertEqual(table_names(open_visible(self.root)), {"ledger", "settlement_lines"})

    def test_truth_database_has_no_visible_tables(self):
        tables = table_names(open_truth(self.root))
        self.assertNotIn("ledger", tables)
        self.assertIn("truth_ledger_processor", tables)

    def test_ledger_date_is_taken_in_utc(self):
        # the time zone of the machine running the tests must not move the date
        row = rows(open_visible(self.root), "select created_date from ledger where txn_id = 'T1'")[0]
        self.assertEqual(row["created_date"], date(2025, 3, 10))

    def test_missing_files_give_a_clear_error(self):
        with self.assertRaises(FileNotFoundError):
            open_visible(self.root / "nowhere")


if __name__ == "__main__":
    unittest.main()
