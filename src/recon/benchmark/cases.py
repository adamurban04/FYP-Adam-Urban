"""turn RecBench into small, self-contained reconciliation exception cases

usage:
  python -m recon.benchmark.cases --set dev225 --seed 4242

for every case two files are written:
  data/cases/<set>/<case_id>.json     what a reconciliation system may see
  private/truth/<set>/<case_id>.json  the answer and the difficulty label

the visible half is built from a database that holds only the ledger and the
settlement lines, so an answer cannot reach a case file by accident. the
answer half is built from a second database that holds only the truth tables
"""
import argparse
import json
import random
import re
from collections import defaultdict
from pathlib import Path

from recon.benchmark.recbench import open_truth, open_visible, rows
from recon.compare import MAX_DATE_GAP_DAYS, compare
from recon.records import LedgerTxn, SettlementLine

QUESTION = "Which settlement line or lines does this ledger transaction correspond to?"

# candidate pool rule, fixed before any system was scored
POOL_SIZE = 8            # pad with ruled-out lines (decoys) up to this many candidates
MIN_DECOYS = 2           # always include at least this many decoys when they exist
MAX_CONSISTENT = 40      # safety cap on lines the comparator cannot rule out
AMOUNT_BAND_SHARE = 0.2  # lines within this share of the amount are close enough to look at
MAX_CLAIMANTS = 5        # other ledger transactions shown for each candidate line
MAX_LOOSE_PARTS = 12     # unlinked pieces of split captures offered when the ledger has no reference

# the evaluation period starts here; development cases come only from before it
TEST_PERIOD_START = "2025-10-01"

DIFFICULTIES = ["exact", "fee_net", "fx", "date_shifted", "one_to_many",
                "missing_ref", "duplicate", "ambiguous", "unmatched"]
SETS = {
    # the hard types are over-sampled on purpose so every type can be scored
    "dev225": {"stratified": {name: 25 for name in DIFFICULTIES}},
    # RecBench's natural mix, mostly easy, to show what a typical day looks like
    "natural500": {"natural": 500},
    # larger versions for the deterministic systems, which cost nothing to run;
    # the small sets above stay for language-model runs, where every case costs
    "dev900": {"stratified": {name: 100 for name in DIFFICULTIES}},
    "natural5000": {"natural": 5000},
}
# small subsets of an existing set, for model runs; same cases, so results compare directly
SUBSETS = {"pilot18": {"from": "dev225", "per_type": 2}}

_PART_SUFFIX = re.compile(r"-\d{1,2}$")


def base_reference(ref: str | None) -> str | None:
    # split captures carry the original reference with a -1, -2 ... suffix
    return _PART_SUFFIX.sub("", ref) if ref else ref


# visible half

def _amount_proxy_sql() -> str:
    # the line amount roughly in the ledger currency, only used to pick nearby lines
    scale = ("(case when gross_currency = 'JPY' and settle_currency <> 'JPY' then 100.0 "
             "when gross_currency <> 'JPY' and settle_currency = 'JPY' then 0.01 else 1.0 end)")
    return f"coalesce(gross_amount_minor, net_amount_minor / coalesce(fx_rate, 1.0) / {scale})"


def nearby_lines(con, txn: LedgerTxn) -> list[SettlementLine]:
    band = abs(txn.amount_minor) * AMOUNT_BAND_SHARE + 100
    found = rows(con, (
        "select * from settlement_lines where processor = ? and entity_id = ? "
        "and gross_currency = ? and abs(date_diff('day', sales_date, ?::date)) <= ? and ("
        "  processor_txn_ref = ? or starts_with(processor_txn_ref, ?) or merchant_ref = ? "
        f"  or abs({_amount_proxy_sql()} - ?) <= ? "
        # without a processor reference, a split capture can only be found from its pieces:
        # smaller lines with no order reference whose own reference ends in -1, -2 ...
        "  or (? and merchant_ref is null and regexp_matches(processor_txn_ref, '-[0-9]{1,2}$') "
        f"      and abs({_amount_proxy_sql()}) < abs(?)))"
    ), [txn.processor, txn.entity_id, txn.currency, txn.created_date, MAX_DATE_GAP_DAYS,
        txn.processor_ref or "", (txn.processor_ref or "\x00") + "-", txn.order_id or "",
        txn.amount_minor, band, txn.processor_ref is None, txn.amount_minor])
    return [SettlementLine.from_row(row) for row in found]


def is_loose_part(txn: LedgerTxn, line: SettlementLine, result: dict) -> bool:
    """an unlinked piece of some split capture that could belong to this transaction"""
    return (txn.processor_ref is None and result["reference"] == "none"
            and bool(_PART_SUFFIX.search(line.processor_txn_ref or ""))
            and result["same_processor"] and result["same_entity"] and result["same_currency"]
            and result["type_fits"] and abs(result["date_gap_days"]) <= MAX_DATE_GAP_DAYS)


def select_pool(txn: LedgerTxn, lines: list[SettlementLine]) -> list[SettlementLine]:
    """keep every line the comparator cannot rule out, then pad with the closest decoys

    the rule looks only at visible fields, and the pool is sorted by id so the
    position of a line says nothing about whether it is the answer
    """
    consistent, loose_parts, decoys = [], [], []
    for line in lines:
        result = compare(txn, line)
        if result["consistent"]:
            consistent.append((result["link_strength"], line))
        elif is_loose_part(txn, line, result):
            loose_parts.append(line)
        else:
            decoys.append((0, line))
    consistent.sort(key=lambda pair: (-pair[0], pair[1].line_id))
    kept = [line for _, line in consistent[:MAX_CONSISTENT]]
    kept += sorted(loose_parts, key=lambda line: line.line_id)[:MAX_LOOSE_PARTS]

    def distance(line: SettlementLine) -> int:
        reported = line.gross_amount_minor
        return abs((reported if reported is not None else line.net_amount_minor) - txn.amount_minor)

    decoys = sorted((line for _, line in decoys), key=lambda line: (distance(line), line.line_id))
    kept += decoys[:max(MIN_DECOYS, POOL_SIZE - len(kept))]
    return sorted(kept, key=lambda line: line.line_id)


def claimants(con, txn: LedgerTxn, line: SettlementLine) -> list[LedgerTxn]:
    """other ledger transactions that this line could also belong to"""
    proxy = line.gross_amount_minor
    if proxy is None:
        proxy = line.net_amount_minor
    band = abs(proxy) * AMOUNT_BAND_SHARE + 3000
    found = rows(con, (
        "select * from ledger where txn_id <> ? and processor = ? and entity_id = ? "
        "and currency = ? and abs(date_diff('day', created_date, ?::date)) <= ? "
        "and (processor_ref = ? or order_id = ? or abs(amount_minor - ?) <= ?) "
        "order by txn_id limit 400"
    ), [txn.txn_id, line.processor, line.entity_id, line.gross_currency, line.sales_date,
        MAX_DATE_GAP_DAYS, base_reference(line.processor_txn_ref) or "",
        line.merchant_ref or "", proxy, band])
    ranked = []
    for row in found:
        other = LedgerTxn.from_row(row)
        result = compare(other, line)
        if result["consistent"]:
            ranked.append((-result["link_strength"], other.txn_id, other))
    ranked.sort(key=lambda item: item[:2])
    return [other for _, _, other in ranked[:MAX_CLAIMANTS]]


def build_case(con, case_id: str, txn_id: str) -> dict:
    found = rows(con, "select * from ledger where txn_id = ?", [txn_id])
    if not found:
        raise KeyError(f"ledger:{txn_id} not found")
    txn = LedgerTxn.from_row(found[0])
    pool = select_pool(txn, nearby_lines(con, txn))
    return {
        "case_id": case_id,
        "task": "ledger_settlement",
        "question": QUESTION,
        "target": txn.to_dict(),
        "candidates": [line.to_dict() for line in pool],
        # for each candidate, other ledger transactions it could belong to
        "claimants": {line.locator: [other.to_dict() for other in claimants(con, txn, line)]
                      for line in pool},
    }


# answer half (truth database only)

def _ids(truth, sql: str, params: list) -> list[str]:
    return sorted(row[0] for row in truth.execute(sql, params).fetchall())


def gold_answer(truth, txn_id: str, difficulty: str) -> dict:
    if difficulty == "unmatched":
        return {"gold_action": "no_match", "gold_ids": [], "rival_ids": []}
    true_lines = [f"settlement_lines:{line_id}" for line_id in _ids(
        truth, "select line_id from truth_ledger_processor where txn_id = ?", [txn_id])]
    if difficulty == "ambiguous":
        # the generator made these indistinguishable, so the right action is review
        group = _ids(truth, (
            "select line_id from labels_processor where amb_group_id = "
            "(select amb_group_id from labels_ledger where txn_id = ?)"), [txn_id])
        return {"gold_action": "review", "gold_ids": [], "truth_ids": true_lines,
                "rival_ids": [f"settlement_lines:{line_id}" for line_id in group]}
    rivals = []
    if difficulty == "duplicate":
        # the copy of the true line is the rival that has to be ruled out
        copies = _ids(truth, (
            "select line_id from labels_processor where dup_group_id >= 0 and dup_group_id in "
            "(select dup_group_id from labels_processor where line_id in "
            "(select line_id from truth_ledger_processor where txn_id = ?))"), [txn_id])
        rivals = [f"settlement_lines:{c}" for c in copies
                  if f"settlement_lines:{c}" not in true_lines]
    return {"gold_action": "match", "gold_ids": true_lines, "rival_ids": rivals}


def sample_targets(visible, truth, spec: dict, seed: int) -> list[tuple[str, str]]:
    """pick ledger transactions from the development period; the same seed picks the same ones"""
    dev_ids = {row[0] for row in visible.execute(
        "select txn_id from ledger where created_date < ?::date", [TEST_PERIOD_START]).fetchall()}
    labels = {txn_id: kind for txn_id, kind in truth.execute(
        "select txn_id, match_type from labels_ledger").fetchall() if txn_id in dev_ids}
    picked = []
    for difficulty, count in spec.get("stratified", {}).items():
        ids = sorted(txn_id for txn_id, kind in labels.items() if kind == difficulty)
        # a text seed keeps python's generator reproducible across versions
        chosen = random.Random(f"{seed}:{difficulty}").sample(ids, min(count, len(ids)))
        picked += [(txn_id, difficulty) for txn_id in chosen]
    if "natural" in spec:
        ids = sorted(labels)
        chosen = random.Random(f"{seed}:natural").sample(ids, spec["natural"])
        picked += [(txn_id, labels[txn_id]) for txn_id in chosen]
    # shuffle so the case number says nothing about the difficulty
    picked.sort()
    random.Random(f"{seed}:order").shuffle(picked)
    return picked


def write_json(path: Path, data) -> None:
    # sorted keys make the output byte-identical for the same seed
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True, default=str) + "\n")


def build_set(root: Path, set_name: str, seed: int, cases_dir: Path, truth_dir: Path) -> dict:
    visible, truth = open_visible(root), open_truth(root)
    targets = sample_targets(visible, truth, SETS[set_name], seed)
    unreachable = []
    for number, (txn_id, difficulty) in enumerate(targets, start=1):
        case_id = f"c{number:04d}"
        case = build_case(visible, case_id, txn_id)
        answer = {"case_id": case_id, "target": case["target"]["locator"],
                  "difficulty": difficulty, **gold_answer(truth, txn_id, difficulty)}
        answer.setdefault("truth_ids", answer["gold_ids"])
        offered = {line["locator"] for line in case["candidates"]}
        answer["gold_reachable"] = set(answer["gold_ids"]) <= offered
        if not answer["gold_reachable"]:
            unreachable.append(case_id)
        write_json(cases_dir / set_name / f"{case_id}.json", case)
        write_json(truth_dir / set_name / f"{case_id}.json", answer)

    manifest = json.loads((root / "manifest.json").read_text())
    summary = {
        "set": set_name, "seed": seed, "cases": len(targets),
        "recbench": {key: manifest[key] for key in ["generator_version", "tier", "seed"]},
        "development_period_before": TEST_PERIOD_START,
        "pool_rule": {"POOL_SIZE": POOL_SIZE, "MIN_DECOYS": MIN_DECOYS,
                      "MAX_CONSISTENT": MAX_CONSISTENT, "AMOUNT_BAND_SHARE": AMOUNT_BAND_SHARE,
                      "MAX_CLAIMANTS": MAX_CLAIMANTS, "MAX_LOOSE_PARTS": MAX_LOOSE_PARTS},
    }
    write_json(cases_dir / set_name / "manifest.json", summary)
    # the difficulty mix is answer information, so it stays with the truth
    write_json(truth_dir / set_name / "manifest.json",
               {**summary, "spec": SETS[set_name], "gold_unreachable": unreachable})
    return {"cases": len(targets), "gold_unreachable": unreachable}


def build_subset(name: str, cases_dir: Path, truth_dir: Path) -> int:
    """copy the first few cases of each difficulty type from a set that is already built"""
    spec = SUBSETS[name]
    taken = defaultdict(int)
    for path in sorted((truth_dir / spec["from"]).glob("c*.json")):
        answer = json.loads(path.read_text())
        if taken[answer["difficulty"]] >= spec["per_type"]:
            continue
        taken[answer["difficulty"]] += 1
        case = json.loads((cases_dir / spec["from"] / path.name).read_text())
        write_json(cases_dir / name / path.name, case)
        write_json(truth_dir / name / path.name, answer)
    write_json(cases_dir / name / "manifest.json", {"set": name, "subset_of": spec["from"],
                                                    "cases": sum(taken.values())})
    return sum(taken.values())


def main() -> None:
    parser = argparse.ArgumentParser(description="build a case set from RecBench")
    parser.add_argument("--set", required=True, choices=sorted(SETS) + sorted(SUBSETS))
    parser.add_argument("--seed", type=int, default=4242)
    parser.add_argument("--recbench", type=Path, default=Path("data/recbench-small"))
    parser.add_argument("--cases-dir", type=Path, default=Path("data/cases"))
    parser.add_argument("--truth-dir", type=Path, default=Path("private/truth"))
    args = parser.parse_args()
    if args.set in SUBSETS:
        count = build_subset(args.set, args.cases_dir, args.truth_dir)
        print(f"{count} cases copied to {args.cases_dir / args.set}")
        return
    result = build_set(args.recbench, args.set, args.seed, args.cases_dir, args.truth_dir)
    print(f"{result['cases']} cases written to {args.cases_dir / args.set}")
    print(f"answer not among the candidates: {len(result['gold_unreachable'])}")


if __name__ == "__main__":
    main()
