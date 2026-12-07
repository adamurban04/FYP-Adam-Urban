# a tiny RecBench-shaped dataset written to parquet, for tests that need the real loader
import json
from pathlib import Path

import duckdb

LEDGER_COLUMNS = ("txn_id, order_id, type, entity_id, currency, amount_minor, created_at, "
                  "processor, processor_ref, customer_ref, original_txn_id, status")
LEDGER = [
    # T1 settles exactly as L1; T2 has no settlement line at all; T3 owns L3
    ("T1", "ORD-1", "charge", "E1", "USD", 10000, "2025-03-10 12:00:00+00", "stratus", "ch_aaaa1111"),
    ("T2", "ORD-2", "charge", "E1", "USD", 10100, "2025-03-10 13:00:00+00", "stratus", "ch_bbbb2222"),
    ("T3", "ORD-3", "charge", "E1", "USD", 9900, "2025-03-10 14:00:00+00", "stratus", "ch_cccc3333"),
]
LINES = [
    ("L1", "ch_aaaa1111", "ORD-1", 10000, 300, 9700, "P1"),
    ("L3", "ch_cccc3333", "ORD-3", 9900, 297, 9603, "P1"),
]
TRUTH = {
    "truth_ledger_processor": "select * from (values ('T1', 'L1', 'capture'), ('T3', 'L3', 'capture')) "
                              "v(txn_id, line_id, relation)",
    "labels_ledger": "select * from (values ('T1', 'exact', true, -1, 'full'), "
                     "('T2', 'unmatched', false, -1, 'full'), ('T3', 'exact', true, -1, 'full')) "
                     "v(txn_id, match_type, is_matchable, amb_group_id, ref_scenario)",
    "labels_processor": "select * from (values ('L1', 'transaction', -1, -1), "
                        "('L3', 'transaction', -1, -1)) v(line_id, role, dup_group_id, amb_group_id)",
}


def write_fixture(root: Path) -> None:
    con = duckdb.connect()
    ledger = ", ".join(
        f"('{t}', '{o}', '{k}', '{e}', '{c}', {a}::bigint, timestamptz '{d}', '{p}', '{r}', "
        "'C1', null, 'captured')" for t, o, k, e, c, a, d, p, r in LEDGER)
    lines = ", ".join(
        f"('{i}', 'stratus', 'capture', '{r}', '{m}', 'E1', 'USD', {g}::bigint, {f}::bigint, "
        f"{n}::bigint, 'USD', null::double, date '2025-03-10', '{p}')"
        for i, r, m, g, f, n, p in LINES)
    tables = {
        "ledger": f"select * from (values {ledger}) v({LEDGER_COLUMNS})",
        "settlement_lines": f"select * from (values {lines}) v(line_id, processor, line_type, "
                            "processor_txn_ref, merchant_ref, entity_id, gross_currency, "
                            "gross_amount_minor, fee_amount_minor, net_amount_minor, "
                            "settle_currency, fx_rate, sales_date, payout_id)",
        **TRUTH,
    }
    for table, sql in tables.items():
        (root / table).mkdir(parents=True)
        con.execute(f"copy ({sql}) to '{root / table / 'part-0000.parquet'}' (format parquet)")
    (root / "manifest.json").write_text(json.dumps(
        {"generator_version": "test", "tier": "fixture", "seed": 0}))
