import unittest

from recon.records import record_from_dict
from tests.helpers import ledger, line


class RecordTests(unittest.TestCase):
    def test_records_survive_a_round_trip_through_json_form(self):
        for record in [ledger(), line(gross=None, fee=None, fx_rate="0.550946")]:
            with self.subTest(record=record.locator):
                self.assertEqual(record_from_dict(record.to_dict()), record)

    def test_float_amounts_are_rejected(self):
        with self.assertRaises(TypeError):
            ledger(amount=100.0)
        with self.assertRaises(TypeError):
            line(net=9700.0)

    def test_missing_gross_amount_is_allowed(self):
        # fee_net lines only report the net amount
        self.assertIsNone(line(gross=None, fee=None).gross_amount_minor)

    def test_locator_names_the_source_table(self):
        self.assertEqual(ledger().locator, "ledger:T1")
        self.assertEqual(line().locator, "settlement_lines:L1")

    def test_unknown_table_is_rejected(self):
        with self.assertRaises(ValueError):
            record_from_dict({"locator": "payouts:P1"})


if __name__ == "__main__":
    unittest.main()
