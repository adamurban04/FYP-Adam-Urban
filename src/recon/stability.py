"""stability controls: rerun the proposer on a changed view of the case and
withhold automation when the decision changes

  swap     the proposed line and its closest plausible rival exchange identities
           (id and position); the evidence inside each line stays the same
  repeat   the same case again, unchanged
  shuffle  every candidate line takes another line's identity at random

a proposer that decides from the evidence gives the same answer on every view.
one that decides from labels, positions or chance does not, and the case is
sent to review. the rerun's answer is mapped back to the original identities
before it is compared, and everything is written to the audit trail
"""
import random

from recon.compare import compare
from recon.records import record_from_dict
from recon.tools import CaseTools

KINDS = ("swap", "repeat", "shuffle")


def closest_rival(case: dict, proposal: dict) -> str | None:
    """the other candidate line that fits the target best: the one most worth swapping in"""
    target = record_from_dict(case["target"])
    ranked = []
    for candidate in case["candidates"]:
        if candidate["locator"] in proposal["line_ids"]:
            continue
        line = record_from_dict(candidate)
        result = compare(target, line)
        if not result["consistent"]:
            continue
        reported = line.gross_amount_minor if line.gross_amount_minor is not None else line.net_amount_minor
        ranked.append((-result["link_strength"], abs(result["date_gap_days"]),
                       abs(reported - target.amount_minor), candidate["locator"]))
    return min(ranked)[-1] if ranked else None


def identity_mapping(case: dict, proposal: dict, kind: str) -> tuple[dict, str | None]:
    """which candidate takes which identity in the changed view"""
    locators = [candidate["locator"] for candidate in case["candidates"]]
    mapping = {locator: locator for locator in locators}
    if kind == "swap":
        rival = closest_rival(case, proposal)
        if rival is None or not proposal["line_ids"]:
            return mapping, None
        proposed = proposal["line_ids"][0]
        mapping[proposed], mapping[rival] = rival, proposed
        return mapping, rival
    if kind == "shuffle":
        names = list(locators)
        random.Random(f"{case['case_id']}:shuffle").shuffle(names)
        return dict(zip(locators, names)), None
    return mapping, None


def relabel(case: dict, mapping: dict) -> dict:
    """the same case with candidate lines renamed; each line keeps its content and claimants"""
    candidates = []
    for candidate in case["candidates"]:
        new_locator = mapping[candidate["locator"]]
        candidates.append({**candidate, "locator": new_locator,
                           "line_id": new_locator.split(":", 1)[1]})
    return {
        **case,
        "candidates": sorted(candidates, key=lambda line: line["locator"]),
        "claimants": {mapping[locator]: others for locator, others in case["claimants"].items()},
    }


def check(proposer, case: dict, proposal: dict, kind: str, tools: CaseTools) -> dict:
    """rerun the proposer on the changed view and compare its answer with the original"""
    mapping, rival = identity_mapping(case, proposal, kind)
    changed = relabel(case, mapping)
    back = {new: old for old, new in mapping.items()}
    tools.log("stability_rerun_started", {"kind": kind, "rival": rival,
                                          "renamed": {old: new for old, new in mapping.items() if old != new}})
    rerun_tools = CaseTools(changed, tools.audit_path)
    rerun = proposer(rerun_tools)
    mapped = sorted(back.get(locator, locator) for locator in rerun["line_ids"])
    agrees = rerun["action"] == proposal["action"] and mapped == sorted(proposal["line_ids"])
    result = {"kind": kind, "rival": rival, "rerun_action": rerun["action"],
              "rerun_line_ids": mapped, "agrees": agrees, "tool_calls": rerun_tools.calls}
    if "usage" in rerun:
        # a model proposer's rerun costs tokens too
        result["usage"] = rerun["usage"]
    tools.log("stability_checked", result)
    return result
