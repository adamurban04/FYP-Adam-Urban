import tempfile
import unittest
from datetime import date
from pathlib import Path

import duckdb

from recon.benchmark.recbench import open_truth, open_visible, rows

# one row per table is enough to check how the files are opened
TABLES = {
    "ledger": "select 'T1' txn_id, 'ORD-1' order_id, 'charge' type, 'E1' entity_id, "
              "'USD' currency, 100::bigint amount_minor, "
              "timestamptz '2025-03-10 23:30:00+00' created_at, 'stratus' processor, "
              "'ch_1' processor_ref, 'C1' customer_ref, null original_txn_id, 'captured' status",
    "settlement_lines": "select 'L1' line_id, 'stratus' processor, 'capture' line_type, "
                        "'ch_1' processor_txn_ref, 'ORD-1' merchant_ref, 'E1' entity_id, "
                        "'USD' gross_currency, 100::bigint gross_amount_minor, "
                        "3::bigint fee_amount_minor, 97::bigint net_amount_minor, "
                        "'USD' settle_currency, null::double fx_rate, "
                        "date '2025-03-10' sales_date, 'P1' payout_id",
    "truth_ledger_processor": "select 'T1' txn_id, 'L1' line_id, 'capture' relation",
    "labels_ledger": "select 'T1' txn_id, 'exact' match_type, true is_matchable, "
                     "-1 amb_group_id, 'full' ref_scenario",
    "labels_processor": "select 'L1' line_id, 'transaction' role, -1 dup_group_id, -1 amb_group_id",
}


class RecbenchTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        con = duckdb.connect()
        for table, sql in TABLES.items():
            (self.root / table).mkdir()
            con.execute(f"copy ({sql}) to '{self.root / table / 'part-0000.parquet'}' (format parquet)")

    def test_visible_database_has_no_answer_tables(self):
        con = open_visible(self.root)
        tables = {row["table_name"] for row in rows(con, "select table_name from information_schema.tables")}
        self.assertEqual(tables, {"ledger", "settlement_lines"})

    def test_truth_database_has_no_visible_tables(self):
        con = open_truth(self.root)
        tables = {row["table_name"] for row in rows(con, "select table_name from information_schema.tables")}
        self.assertNotIn("ledger", tables)
        self.assertIn("truth_ledger_processor", tables)

    def test_ledger_date_is_taken_in_utc(self):
        # 23:30 UTC must stay on the 10th whatever the machine's time zone is
        row = rows(open_visible(self.root), "select created_date from ledger")[0]
        self.assertEqual(row["created_date"], date(2025, 3, 10))

    def test_missing_files_give_a_clear_error(self):
        with self.assertRaises(FileNotFoundError):
            open_visible(self.root / "nowhere")


if __name__ == "__main__":
    unittest.main()
