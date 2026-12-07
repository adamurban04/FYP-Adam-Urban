"""systems that decide a case using only the read-only tools

each system returns a proposal: an action (match, no_match or review), the
settlement lines it relies on, and a short reason. the proposal is written to
the audit chain by the runner before anything else happens to it
"""
import random

from recon.compare import parts_add_up
from recon.records import record_from_dict
from recon.tools import CaseTools


def proposal(action: str, line_ids: list[str], reason: str) -> dict:
    return {"action": action, "line_ids": sorted(line_ids), "reason": reason}


def rules(tools: CaseTools) -> dict:
    """strict baseline: same processor reference, same gross amount, same date,
    exactly one such line and no other ledger transaction with that reference.
    everything else goes to review, so it never sends a no_match"""
    target = tools.target
    strict = []
    for candidate in tools.find_candidates():
        result = tools.compare_records(target.locator, candidate["locator"])
        if (result["consistent"] and result["reference"] == "processor_ref"
                and result["amount"] == "gross_equal" and result["date_gap_days"] == 0):
            strict.append(candidate["locator"])
    if not strict:
        return proposal("review", [], "no line with the same reference, amount and date")
    if len(strict) > 1:
        return proposal("review", [], "several lines with the same reference, amount and date")
    others = tools.get_record(strict[0])["other_claimants"]
    if any(other["processor_ref"] == target.processor_ref for other in others):
        return proposal("review", [], "another ledger transaction has the same reference")
    return proposal("match", strict, "one line with the same reference, amount and date")


def greedy(tools: CaseTools) -> dict:
    """a deliberately naive proposer that always commits to an answer

    it stands in for an over-confident model while the gate is tested: it takes
    the best-fitting line (strongest reference link, then smallest date gap)
    and breaks remaining ties at random. it never looks at other claimants and
    never sends a case to review"""
    target = tools.target
    fitting = []
    for candidate in tools.find_candidates():
        result = tools.compare_records(target.locator, candidate["locator"])
        if result["consistent"]:
            fitting.append((candidate, result))
    if not fitting:
        return proposal("no_match", [], "no candidate line fits")
    parts = [c for c, r in fitting if r["amount"] == "part_of_amount"]
    if len(parts) > 1 and parts_add_up(target, [record_from_dict(c) for c in parts]):
        return proposal("match", [c["locator"] for c in parts], "the parts add up to the amount")
    whole = [(c, r) for c, r in fitting if r["amount"] != "part_of_amount"] or fitting
    best = max((r["link_strength"], -abs(r["date_gap_days"])) for _, r in whole)
    tied = sorted(c["locator"] for c, r in whole
                  if (r["link_strength"], -abs(r["date_gap_days"])) == best)
    # seeded by the case id, so a rerun makes the same choice
    chosen = random.Random(tools.case_id).choice(tied)
    return proposal("match", [chosen], f"best fitting line out of {len(tied)} equally good")


SYSTEMS = {"rules": rules, "greedy": greedy}
