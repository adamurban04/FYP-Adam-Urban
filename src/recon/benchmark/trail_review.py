"""checks a reviewer can run on one audit trail without trusting the system that wrote it

replay: recompute the evidence gate from the case file and the records the proposer
  actually retrieved (read back from the trail), compare it with the verdict the trail
  logged, and check that the recorded decision follows from the logged steps.

checklist: a fixed, automatic version of "could a reviewer understand this decision?"
  reason_stated      the decision says why, in words
  evidence_logged    the comparisons behind it are in the trail (each chosen line for a
                     match, every candidate for a no_match, the candidate list for a review)
  rivals_ruled_out   for an automatic decision, every other line the trail shows as fitting
                     has a stated reason for being ruled out

each check is True, False, or None when it does not apply to that trail
"""
import json

from recon import gate


def split_at_proposal(events: list[dict]) -> tuple[list[dict], dict | None]:
    """the proposer's own tool calls, and its proposal"""
    for index, event in enumerate(events):
        if event["event_type"] == "proposal_made":
            proposal = {key: value for key, value in event["data"].items() if key != "system"}
            return events[:index], proposal
    return events, None


def logged(events: list[dict], event_type: str) -> dict | None:
    found = [event["data"] for event in events if event["event_type"] == event_type]
    return found[-1] if found else None


def tool_results(events: list[dict], tool: str) -> list:
    return [event["data"]["result"] for event in events
            if event["event_type"] == "tool_called" and event["data"]["tool"] == tool]


def retrieved_in_trace(events: list[dict]) -> set[str]:
    """every record locator a tool returned, read back from the audit trail itself"""
    found = set()
    for event in events:
        if event["event_type"] != "tool_called":
            continue
        result = event["data"]["result"]
        if isinstance(result, list):
            found.update(result)
        elif isinstance(result, dict) and "record" in result:
            found.add(result["record"]["locator"])
            found.update(other["locator"] for other in result.get("other_claimants", []))
    return found


def replay(case: dict, events: list[dict]) -> dict:
    own_calls, proposal = split_at_proposal(events)
    decision = logged(events, "decision_recorded")
    if proposal is None or decision is None:
        return {"gate_replayed": False, "decision_follows": False}
    verdict = logged(events, "gate_checked")
    gate_replayed = None
    if verdict is not None:
        again = gate.check(case, proposal, retrieved_in_trace(own_calls))
        # the logged verdict went through JSON, so compare it in that form
        gate_replayed = json.loads(json.dumps(again, sort_keys=True)) == json.loads(json.dumps(verdict, sort_keys=True))
    stability = logged(events, "stability_checked")
    withheld = (verdict is not None and not verdict["allowed"]) or (stability is not None and not stability["agrees"])
    expected = ("review", []) if withheld else (proposal["action"], proposal["line_ids"])
    return {"gate_replayed": gate_replayed,
            "decision_follows": (decision["action"], decision["line_ids"]) == expected}


def checklist(events: list[dict]) -> dict:
    own_calls, _ = split_at_proposal(events)
    decision = logged(events, "decision_recorded") or {"action": None, "line_ids": [], "reason": ""}
    comparisons = {result["line"]: result for result in tool_results(own_calls, "compare_records")}
    searches = tool_results(own_calls, "find_candidates")
    # an empty candidate list is evidence too, as long as the search is in the trail
    searched = bool(searches)
    listed = [locator for result in searches for locator in result]
    chosen = set(decision["line_ids"])

    if decision["action"] == "match":
        evidence = bool(chosen) and chosen <= set(comparisons)
    elif decision["action"] == "no_match":
        evidence = searched and set(listed) <= set(comparisons)
    else:
        evidence = searched

    rivals = None
    if decision["action"] in ("match", "no_match"):
        verdict = logged(events, "gate_checked") or {}
        explained = set(verdict.get("excluded_rivals", {}))
        fitting = {line for line, result in comparisons.items() if result["consistent"]} - chosen
        rivals = fitting <= explained

    items = {"reason_stated": bool(decision.get("reason", "").strip()),
             "evidence_logged": evidence, "rivals_ruled_out": rivals}
    items["understandable"] = all(value for value in items.values() if value is not None)
    return items
