"""the evidence gate: software, not the proposing system, decides whether a
proposal may be applied automatically

the gate re-derives every check from the case records with the deterministic
comparator. it never trusts the proposer's reasoning. a proposal that fails
any check is sent to review, and the gate's full working (each check, and why
each rival line was ruled out) is written to the audit trail
"""
from itertools import combinations

from recon.compare import compare, parts_add_up
from recon.records import record_from_dict

FULL_AMOUNT = {"gross_equal", "net_after_fee", "converted_net_after_fee"}
# a set of unlinked lines adding up to the amount could be a split capture
MAX_COMBINATION = 4


def _check(name: str, passed: bool, detail=None) -> dict:
    return {"check": name, "passed": bool(passed), "detail": detail}


def _unpaid_copy(rival, proposed: list) -> bool:
    """the rival repeats a proposed line exactly but was never paid out"""
    if rival.payout_id is not None:
        return False
    return any(
        line.payout_id is not None and line.processor_txn_ref == rival.processor_txn_ref
        and line.gross_amount_minor == rival.gross_amount_minor
        and line.net_amount_minor == rival.net_amount_minor and line.sales_date == rival.sales_date
        for line in proposed)


def _claimed_more_strongly(target, rival, claimants: list) -> str | None:
    """another ledger transaction links to the rival more strongly than the target does"""
    own = compare(target, rival)["link_strength"]
    for other in claimants:
        if compare(other, rival)["link_strength"] > own:
            return other.locator
    return None


def check_match(case: dict, proposal: dict, retrieved: set[str]) -> dict:
    target = record_from_dict(case["target"])
    offered = {c["locator"]: record_from_dict(c) for c in case["candidates"]}
    claimants = {loc: [record_from_dict(o) for o in others] for loc, others in case["claimants"].items()}
    ids = proposal["line_ids"]
    checks = [
        _check("proposed_lines_offered", ids and all(i in offered for i in ids), ids),
        _check("proposed_lines_retrieved", set(ids) <= retrieved, sorted(set(ids) - retrieved)),
    ]
    if not checks[0]["passed"]:
        return {"checks": checks, "excluded_rivals": {}}
    proposed = [offered[i] for i in ids]
    results = {i: compare(target, offered[i]) for i in ids}
    checks.append(_check("each_line_consistent", all(r["consistent"] for r in results.values()),
                         {i: r["consistent"] for i, r in results.items()}))
    if len(ids) == 1:
        reconciles = results[ids[0]]["amount"] in FULL_AMOUNT
    else:
        reconciles = parts_add_up(target, proposed)
    checks.append(_check("amounts_reconcile", reconciles, {i: r["amount"] for i, r in results.items()}))
    strength = min(r["link_strength"] for r in results.values())

    # every other line that fits at least as well must be ruled out by a stated reason
    excluded, unresolved = {}, []
    for locator, rival in sorted(offered.items()):
        if locator in ids:
            continue
        result = compare(target, rival)
        if not result["consistent"]:
            excluded[locator] = f"does not fit (reference {result['reference']}, amount " \
                                f"{result['amount']}, date gap {result['date_gap_days']} days)"
        elif result["link_strength"] < strength and strength >= 2:
            excluded[locator] = f"weaker reference link ({result['reference']})"
        elif _unpaid_copy(rival, proposed):
            excluded[locator] = "unpaid copy of a proposed line"
        elif (owner := _claimed_more_strongly(target, rival, claimants.get(locator, []))):
            excluded[locator] = f"belongs more strongly to {owner}"
        else:
            unresolved.append(locator)
    checks.append(_check("no_unexcluded_rival", not unresolved, unresolved))

    # no other ledger transaction may have an equally good claim on a proposed line
    contested = {}
    for locator in ids:
        for other in claimants.get(locator, []):
            result = compare(other, offered[locator])
            if result["consistent"] and result["link_strength"] >= results[locator]["link_strength"]:
                contested.setdefault(locator, []).append(other.locator)
    checks.append(_check("not_claimed_elsewhere", not contested, contested))
    return {"checks": checks, "excluded_rivals": excluded}


def check_no_match(case: dict) -> dict:
    target = record_from_dict(case["target"])
    lines = [record_from_dict(c) for c in case["candidates"]]
    results = [compare(target, line) for line in lines]
    consistent = [line.locator for line, r in zip(lines, results) if r["consistent"]]
    # lines with no reference that otherwise fit could together be a split capture
    unlinked = [line for line, r in zip(lines, results)
                if r["reference"] == "none" and r["same_processor"] and r["same_entity"]
                and r["same_currency"] and r["type_fits"] and abs(r["date_gap_days"]) <= 2]
    adding_up = None
    for size in range(2, min(MAX_COMBINATION, len(unlinked)) + 1):
        for group in combinations(unlinked, size):
            if parts_add_up(target, list(group)):
                adding_up = [line.locator for line in group]
                break
        if adding_up:
            break
    return {"checks": [_check("no_consistent_candidate", not consistent, consistent),
                       _check("no_unlinked_combination", adding_up is None, adding_up)],
            "excluded_rivals": {}}


def check(case: dict, proposal: dict, retrieved: set[str]) -> dict:
    """the gate's verdict on one proposal"""
    if proposal["action"] == "review":
        verdict = {"checks": [], "excluded_rivals": {}}
    elif proposal["action"] == "match":
        verdict = check_match(case, proposal, retrieved)
    elif proposal["action"] == "no_match":
        verdict = check_no_match(case)
    else:
        verdict = {"checks": [_check("known_action", False, proposal["action"])], "excluded_rivals": {}}
    verdict["failed"] = [c["check"] for c in verdict["checks"] if not c["passed"]]
    verdict["allowed"] = not verdict["failed"]
    return verdict
