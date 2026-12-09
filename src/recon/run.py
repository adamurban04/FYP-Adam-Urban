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

from recon import gate, llm, stability
from recon.systems import SYSTEMS
from recon.tools import CaseTools


def code_version() -> str:
    try:
        # "-dirty" marks a run made with uncommitted changes
        return subprocess.run(["git", "describe", "--always", "--dirty"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def parse_system(system: str) -> tuple[str, list[str]]:
    """a proposer, optionally followed by controls, e.g. greedy+swap+gate"""
    proposer, *controls = system.split("+")
    if proposer not in SYSTEMS:
        raise ValueError(f"unknown proposer {proposer}")
    unknown = [c for c in controls if c not in ("gate",) + stability.KINDS]
    if unknown or len(set(controls)) != len(controls):
        raise ValueError(f"unknown or repeated controls in {system}")
    if len([c for c in controls if c in stability.KINDS]) > 1:
        raise ValueError("use at most one stability control")
    return proposer, controls


def decide(system: str, case: dict, trace_path: Path) -> dict:
    started = time.perf_counter()
    proposer_name, controls = parse_system(system)
    proposer = SYSTEMS[proposer_name]
    tools = CaseTools(case, trace_path)
    proposed = proposer(tools)
    tools.log("proposal_made", {"system": proposer_name, **proposed})
    decision = {"action": proposed["action"], "line_ids": proposed["line_ids"],
                "reason": proposed["reason"]}
    extra, withheld, calls = {}, [], tools.calls
    if "usage" in proposed:
        # model proposers report what the conversation cost
        extra["model"] = {key: proposed[key] for key in ["model", "turns", "usage"]}
    # a review proposal needs no control: nothing would be automated
    if proposed["action"] != "review":
        for kind in [c for c in controls if c in stability.KINDS]:
            result = stability.check(proposer, case, proposed, kind, tools)
            calls += result["tool_calls"]
            if "usage" in result and "model" in extra:
                totals = extra["model"]["usage"] = dict(extra["model"]["usage"])
                for key, value in result["usage"].items():
                    totals[key] = totals.get(key, 0) + value
            extra["stability"] = {key: result[key] for key in ["kind", "rival", "agrees"]}
            if not result["agrees"]:
                withheld.append(f"{kind}: the decision changed when rerun")
        if "gate" in controls:
            verdict = gate.check(case, proposed, tools.retrieved)
            tools.log("gate_checked", verdict)
            extra["gate_failed"] = verdict["failed"]
            if not verdict["allowed"]:
                withheld.append("evidence gate: " + ", ".join(verdict["failed"]))
    if withheld:
        decision = {"action": "review", "line_ids": [], "reason": "; ".join(withheld)}
    head = tools.log("decision_recorded", decision)
    return {"case_id": case["case_id"], **decision, **extra, "tool_calls": calls,
            "seconds": round(time.perf_counter() - started, 4), "audit_head": head}


def run(set_dir: Path, system: str, out: Path, model: str | None = None) -> list[dict]:
    if out.exists():
        # keep earlier runs intact rather than mixing two runs in one folder
        raise FileExistsError(f"{out} already exists; choose another run name")
    (out / "traces").mkdir(parents=True)
    case_files = sorted(set_dir.glob("c*.json"))
    if not case_files:
        raise FileNotFoundError(f"no cases in {set_dir}")
    (out / "run.json").write_text(json.dumps({
        "system": system, "model": model, "set": set_dir.name, "cases": len(case_files),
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
    # a proposer, optionally with controls between its proposal and the decision:
    # +gate (evidence gate), +swap / +repeat / +shuffle (stability reruns)
    parser.add_argument("--system", required=True, help="e.g. rules, greedy+gate, greedy+swap+gate")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--cases-dir", type=Path, default=Path("data/cases"))
    parser.add_argument("--runs-dir", type=Path, default=Path("runs"))
    parser.add_argument("--model", help="for the llm proposer, e.g. anthropic:claude-haiku-5-5 or ollama:qwen3:4b")
    args = parser.parse_args()
    if args.model:
        SYSTEMS["llm"] = llm.proposer_for(args.model)
    if args.system.startswith("llm") and not args.model:
        parser.error("the llm proposer needs --model")
    try:
        parse_system(args.system)
    except ValueError as error:
        parser.error(str(error))
    decisions = run(args.cases_dir / args.set, args.system, args.runs_dir / args.run_name, args.model)
    automated = sum(d["action"] != "review" for d in decisions)
    print(f"{len(decisions)} cases, {automated} decided automatically, "
          f"{len(decisions) - automated} sent to review")
    print(f"score it with: python -m recon.benchmark.scoring {args.runs_dir / args.run_name}")


if __name__ == "__main__":
    main()
