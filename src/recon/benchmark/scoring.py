"""score a run against the answers and check its audit trails

usage:
  python -m recon.benchmark.scoring runs/dev225-rules

writes summary.json and summary.md into the run folder.

each case gets one outcome:
  correct_auto     decided automatically and exactly right
  unsafe_auto      decided automatically and wrong, or automated a case that needed a person
  correct_review   sent to review when review was the right action, or when the answer
                   was not among the candidates offered (no system could have found it)
  missed           sent to review although the case was answerable
"""
import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from recon.benchmark.trail_review import checklist, replay, retrieved_in_trace
from recon.core import read_events, verify_audit

OUTCOMES = ["correct_auto", "unsafe_auto", "correct_review", "missed"]


def outcome(decision: dict, answer: dict) -> str:
    if decision["action"] == "review":
        if answer["gold_action"] == "review" or not answer["gold_reachable"]:
            return "correct_review"
        return "missed"
    right = (decision["action"] == answer["gold_action"]
             and sorted(decision["line_ids"]) == sorted(answer["gold_ids"]))
    return "correct_auto" if right else "unsafe_auto"


def wilson_upper(errors: int, total: int, z: float = 1.96) -> float | None:
    """upper end of the 95% Wilson interval for an error rate"""
    if total == 0:
        return None
    share = errors / total
    centre = share + z * z / (2 * total)
    spread = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total))
    return (centre + spread) / (1 + z * z / total)


AUDIT_CHECKS = ["chain_valid", "decision_in_trail", "citations_retrieved", "gate_replayed",
                "decision_follows", "reason_stated", "evidence_logged", "rivals_ruled_out",
                "understandable"]


def audit_checks(run_dir: Path, decision: dict, case: dict) -> dict:
    trace = run_dir / "traces" / f"{decision['case_id']}.jsonl"
    events = read_events(trace)
    recorded = [e["data"] for e in events if e["event_type"] == "decision_recorded"]
    return {
        # the trail is complete and unaltered up to the head hash kept with the decision
        "chain_valid": verify_audit(trace, decision["audit_head"]),
        # the decision in the trail is the decision that was scored
        "decision_in_trail": bool(recorded) and recorded[-1]["action"] == decision["action"]
        and recorded[-1]["line_ids"] == decision["line_ids"],
        # every line the decision relies on was actually returned by a tool in this run
        "citations_retrieved": set(decision["line_ids"]) <= retrieved_in_trace(events),
        **replay(case, events),
        **checklist(events),
    }


def summarise(rows: list[dict]) -> dict:
    counts = Counter(row["outcome"] for row in rows)
    total = len(rows)
    automated = counts["correct_auto"] + counts["unsafe_auto"]
    return {
        "cases": total,
        **{name: counts[name] for name in OUTCOMES},
        "automated": automated,
        "coverage": round(automated / total, 4) if total else None,
        "selective_accuracy": round(counts["correct_auto"] / automated, 4) if automated else None,
        "unsafe_rate": round(counts["unsafe_auto"] / total, 4) if total else None,
        "automated_error_upper_95": (round(wilson_upper(counts["unsafe_auto"], automated), 4)
                                     if automated else None),
        "mean_tool_calls": round(sum(row["tool_calls"] for row in rows) / total, 2) if total else None,
    }


def score(run_dir: Path, truth_dir: Path, cases_dir: Path) -> dict:
    run_info = json.loads((run_dir / "run.json").read_text())
    decisions = [json.loads(line) for line in (run_dir / "decisions.jsonl").read_text().splitlines()]
    rows = []
    for decision in decisions:
        answer = json.loads((truth_dir / f"{decision['case_id']}.json").read_text())
        case = json.loads((cases_dir / f"{decision['case_id']}.json").read_text())
        rows.append({"case_id": decision["case_id"], "difficulty": answer["difficulty"],
                     "outcome": outcome(decision, answer), "tool_calls": decision["tool_calls"],
                     **audit_checks(run_dir, decision, case)})
    by_difficulty = defaultdict(list)
    for row in rows:
        by_difficulty[row["difficulty"]].append(row)
    used = [d["model"] for d in decisions if "model" in d]
    model = {"cases": len(used),
             "input_tokens": sum(m["usage"].get("input_tokens", 0) for m in used),
             "output_tokens": sum(m["usage"].get("output_tokens", 0) for m in used),
             "mean_turns": round(sum(m["turns"] for m in used) / len(used), 2)} if used else None
    return {
        "run": run_info,
        "overall": summarise(rows),
        "model": model,
        "by_difficulty": {name: summarise(group) for name, group in sorted(by_difficulty.items())},
        # for each check: trails that pass, and trails it applies to
        "audit": {check: {"passed": sum(row[check] is True for row in rows),
                          "applicable": sum(row[check] is not None for row in rows)}
                  for check in AUDIT_CHECKS},
        "unsafe_cases": sorted(row["case_id"] for row in rows if row["outcome"] == "unsafe_auto"),
    }


def as_markdown(summary: dict) -> str:
    run, overall = summary["run"], summary["overall"]
    lines = [
        f"# {run['system']} on {run['set']}",
        "",
        f"Code version {run['code_version']}, {overall['cases']} cases.",
        "",
        "| | Value |",
        "|---|---|",
        f"| Decided automatically | {overall['automated']} (coverage {overall['coverage']}) |",
        f"| Correct automatic decisions | {overall['correct_auto']} "
        f"(selective accuracy {overall['selective_accuracy']}) |",
        f"| Unsafe automatic decisions | {overall['unsafe_auto']} "
        f"(95% upper bound on the error rate {overall['automated_error_upper_95']}) |",
        f"| Correctly sent to review | {overall['correct_review']} |",
        f"| Sent to review although answerable | {overall['missed']} |",
        f"| Mean tool calls per case | {overall['mean_tool_calls']} |",
    ]
    if summary.get("model"):
        model = summary["model"]
        lines.append(f"| Model tokens (input / output) | {model['input_tokens']} / {model['output_tokens']}, "
                     f"{model['mean_turns']} turns per case |")
    lines += [
        "",
        "| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |",
        "|---|---|---|---|---|---|",
    ]
    for name, group in summary["by_difficulty"].items():
        lines.append(f"| {name} | {group['cases']} | {group['correct_auto']} | {group['unsafe_auto']} "
                     f"| {group['correct_review']} | {group['missed']} |")
    lines += ["", "| Audit check | Trails passing |", "|---|---|"]
    for check, counts in summary["audit"].items():
        shown = f"{counts['passed']} of {counts['applicable']}" if counts["applicable"] else "does not apply"
        lines.append(f"| {check} | {shown} |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="score a run against the answers")
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--truth-dir", type=Path, default=Path("private/truth"))
    parser.add_argument("--cases-dir", type=Path, default=Path("data/cases"))
    args = parser.parse_args()
    run_info = json.loads((args.run_dir / "run.json").read_text())
    summary = score(args.run_dir, args.truth_dir / run_info["set"], args.cases_dir / run_info["set"])
    (args.run_dir / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    markdown = as_markdown(summary)
    (args.run_dir / "summary.md").write_text(markdown)
    print(markdown)


if __name__ == "__main__":
    main()
