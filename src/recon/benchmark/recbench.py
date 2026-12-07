"""open the RecBench parquet files as two separate duckdb databases

the visible database holds only what a reconciliation system may look at.
the truth database holds the answers and difficulty labels. keeping them in
two connections means a case built from the visible one cannot pick up an
answer by accident
"""
from pathlib import Path

import duckdb

# the tables used by the ledger-to-settlement pairing
VISIBLE_TABLES = ("ledger", "settlement_lines")
TRUTH_TABLES = ("truth_ledger_processor", "labels_ledger", "labels_processor")


def _source(root: Path, table: str) -> str:
    files = root / table
    if not any(files.glob("*.parquet")):
        raise FileNotFoundError(f"no parquet files in {files}; run scripts/fetch_recbench.py")
    return f"read_parquet('{(files / '*.parquet').as_posix()}')"


def open_visible(root: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    # ledger times are stored with a time zone; dates are taken in UTC everywhere
    con.execute("set TimeZone = 'UTC'")
    con.execute(
        "create table ledger as select txn_id, order_id, type, entity_id, currency, "
        "amount_minor, created_at::date as created_date, processor, processor_ref "
        f"from {_source(root, 'ledger')}"
    )
    con.execute(f"create table settlement_lines as select * from {_source(root, 'settlement_lines')}")
    return con


def open_truth(root: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    for table in TRUTH_TABLES:
        con.execute(f"create table {table} as select * from {_source(root, table)}")
    return con


def rows(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> list[dict]:
    cursor = con.execute(sql, params or [])
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]
