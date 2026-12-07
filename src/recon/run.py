"""run one system over a case set and keep a full audit trail for every case

usage:
  python -m recon.run --set dev225 --system rules --run-name dev225-rules

writes, under runs/<run-name>/:
  traces/<case_id>.jsonl   the hash-chained audit trail of each case
  decisions.jsonl          one line per case: the decision and the trail's head hash
  run.json                 what was run, on which code version
this module never reads the answers; scoring is a separate step
"""
import argparse
import json
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from recon import gate
from recon.systems import SYSTEMS
from recon.tools import CaseTools


def code_version() -> str:
    try:
        # "-dirty" marks a run made with uncommitted changes
        return subprocess.run(["git", "describe", "--always", "--dirty"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def decide(system: str, case: dict, trace_path: Path) -> dict:
    started = time.perf_counter()
    proposer, gated = system.removesuffix("+gate"), system.endswith("+gate")
    tools = CaseTools(case, trace_path)
    proposed = SYSTEMS[proposer](tools)
    tools.log("proposal_made", {"system": proposer, **proposed})
    decision = {"action": proposed["action"], "line_ids": proposed["line_ids"],
                "reason": proposed["reason"]}
    extra = {}
    if gated:
        verdict = gate.check(case, proposed, tools.retrieved)
        tools.log("gate_checked", verdict)
        extra["gate_failed"] = verdict["failed"]
        if not verdict["allowed"]:
            decision = {"action": "review", "line_ids": [],
                        "reason": "evidence gate: " + ", ".join(verdict["failed"])}
    head = tools.log("decision_recorded", decision)
    return {"case_id": case["case_id"], **decision, **extra, "tool_calls": tools.calls,
            "seconds": round(time.perf_counter() - started, 4), "audit_head": head}


def run(set_dir: Path, system: str, out: Path) -> list[dict]:
    if out.exists():
        # keep earlier runs intact rather than mixing two runs in one folder
        raise FileExistsError(f"{out} already exists; choose another run name")
    (out / "traces").mkdir(parents=True)
    case_files = sorted(set_dir.glob("c*.json"))
    if not case_files:
        raise FileNotFoundError(f"no cases in {set_dir}")
    (out / "run.json").write_text(json.dumps({
        "system": system, "set": set_dir.name, "cases": len(case_files),
        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "code_version": code_version(), "python": platform.python_version(),
    }, indent=1) + "\n")
    decisions = []
    with (out / "decisions.jsonl").open("w") as stream:
        for path in case_files:
            case = json.loads(path.read_text())
            decision = decide(system, case, out / "traces" / f"{case['case_id']}.jsonl")
            stream.write(json.dumps(decision, sort_keys=True) + "\n")
            decisions.append(decision)
    return decisions


def main() -> None:
    parser = argparse.ArgumentParser(description="run a system over a case set")
    parser.add_argument("--set", required=True)
    # "+gate" puts the evidence gate between a system's proposal and the decision
    choices = sorted(SYSTEMS) + [name + "+gate" for name in sorted(SYSTEMS)]
    parser.add_argument("--system", required=True, choices=choices)
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--cases-dir", type=Path, default=Path("data/cases"))
    parser.add_argument("--runs-dir", type=Path, default=Path("runs"))
    args = parser.parse_args()
    decisions = run(args.cases_dir / args.set, args.system, args.runs_dir / args.run_name)
    automated = sum(d["action"] != "review" for d in decisions)
    print(f"{len(decisions)} cases, {automated} decided automatically, "
          f"{len(decisions) - automated} sent to review")
    print(f"score it with: python -m recon.benchmark.scoring {args.runs_dir / args.run_name}")


if __name__ == "__main__":
    main()
