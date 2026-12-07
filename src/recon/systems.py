"""systems that decide a case using only the read-only tools

each system returns a proposal: an action (match, no_match or review), the
settlement lines it relies on, and a short reason. the proposal is written to
the audit chain by the runner before anything else happens to it
"""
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


SYSTEMS = {"rules": rules}
