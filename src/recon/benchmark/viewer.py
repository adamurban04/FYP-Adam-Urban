"""a plain static page per run, for looking at results and audit trails on screen

usage:
  python -m recon.benchmark.viewer runs/dev225-greedy runs/dev225-greedy-gate
  open output/viewer/index.html

this is a development view for reading runs, not the review screen planned for later.
it reads the run folder, its trails, the case files and the answers, and writes
static HTML (no server, no external files). answers are shown, so the pages stay local.
"""
import argparse
import json
from html import escape
from pathlib import Path

from recon.benchmark.scoring import outcome
from recon.core import read_events

OUTCOME_LABELS = {"correct_auto": "Correct, automatic", "unsafe_auto": "Wrong, automatic",
                  "correct_review": "Correctly sent to review", "missed": "Sent to review, answerable"}
CORRECT_SHOWN = 60  # correct automatic decisions are many and alike; show only the first ones

STYLE = """
:root { --text:#1d1d1f; --muted:#6e6e73; --line:#e5e5ea; --soft:#f5f5f7;
        --good:#248a3d; --bad:#d70015; --wait:#b25000; --calm:#6e6e73; }
* { box-sizing:border-box; }
body { margin:0; font:14px/1.45 -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif;
       color:var(--text); background:#fff; }
main { max-width:1080px; margin:0 auto; padding:48px 32px 96px; }
h1 { font-size:28px; font-weight:600; letter-spacing:-0.01em; margin:0 0 4px; }
h2 { font-size:17px; font-weight:600; margin:40px 0 12px; }
p.sub { color:var(--muted); margin:0 0 32px; }
a { color:inherit; }
table { border-collapse:collapse; width:100%; }
th { text-align:left; font-weight:500; color:var(--muted); font-size:12px; }
th, td { padding:8px 10px; border-bottom:1px solid var(--line); vertical-align:top; }
td.n, th.n { text-align:right; font-variant-numeric:tabular-nums; }
.stats { display:flex; gap:40px; margin:8px 0 8px; }
.stat b { display:block; font-size:24px; font-weight:600; font-variant-numeric:tabular-nums; }
.stat span { color:var(--muted); font-size:12px; }
.dot { display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:8px; }
.correct_auto { background:var(--good); } .unsafe_auto { background:var(--bad); }
.correct_review { background:var(--calm); } .missed { background:var(--wait); }
.filters button { font:inherit; border:1px solid var(--line); background:#fff; border-radius:14px;
                  padding:3px 12px; margin:0 6px 12px 0; cursor:pointer; color:var(--text); }
.filters button.on { background:var(--text); color:#fff; border-color:var(--text); }
details { border-bottom:1px solid var(--line); }
summary { padding:10px 4px; cursor:pointer; list-style:none; display:flex; gap:16px; }
summary::-webkit-details-marker { display:none; }
summary .id { width:56px; color:var(--muted); } summary .kind { width:110px; color:var(--muted); }
.case { padding:4px 4px 24px; }
.case table { font-size:12.5px; margin-bottom:16px; }
.scroll { overflow-x:auto; }
.case td { white-space:nowrap; } .case td.why { white-space:normal; min-width:240px; }
tr.target td { background:var(--soft); }
.tag { font-size:11px; padding:1px 7px; border-radius:9px; border:1px solid var(--line); white-space:nowrap; }
.tag.chosen { border-color:var(--text); }
.tag.answer { border-color:var(--good); color:var(--good); }
ol.trail { margin:0; padding-left:22px; color:var(--text); }
ol.trail li { margin:3px 0; } ol.trail .muted, .muted { color:var(--muted); }
.pick { margin:0 0 10px; display:flex; flex-wrap:wrap; gap:6px 16px; align-items:center; }
.pick .muted { width:64px; font-size:12px; }
.pick label { cursor:pointer; white-space:nowrap; }
.pick input { accent-color:#1d1d1f; margin:0 4px 0 0; vertical-align:-1px; }
.ok { color:var(--good); } .no { color:var(--bad); }
"""

FILTER_SCRIPT = """
document.querySelectorAll('.filters button').forEach(function (button) {
  button.addEventListener('click', function () {
    document.querySelectorAll('.filters button').forEach(function (b) { b.classList.remove('on'); });
    button.classList.add('on');
    var wanted = button.dataset.outcome;
    document.querySelectorAll('details[data-outcome]').forEach(function (row) {
      row.style.display = (wanted === 'all' || row.dataset.outcome === wanted) ? '' : 'none';
    });
  });
});
"""


def page(title: str, body: str, script: str = "") -> str:
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{escape(title)}</title>"
            f"<meta name='viewport' content='width=device-width, initial-scale=1'><style>{STYLE}</style></head>"
            f"<body><main>{body}</main><script>{script}</script></body></html>")


def money(minor) -> str:
    return "" if minor is None else f"{minor / 100:,.2f}"


def short(locator: str) -> str:
    return locator.split(":", 1)[1]


def describe_event(event: dict) -> str:
    kind, data = event["event_type"], event["data"]
    if kind == "case_opened":
        return f"Case opened for {escape(short(data['target']))}"
    if kind == "tool_called":
        tool, args, result = data["tool"], data["arguments"], data["result"]
        if tool == "find_candidates":
            return f"<b>find_candidates</b> <span class='muted'>returned {len(result)} lines</span>"
        if tool == "get_record":
            others = len(result.get("other_claimants", []))
            extra = f", {others} other claimants" if "other_claimants" in result else ""
            return f"<b>get_record</b> {escape(short(args['locator']))} <span class='muted'>{extra}</span>"
        verdict = "fits" if result["consistent"] else "does not fit"
        return (f"<b>compare_records</b> {escape(short(args['line']))} <span class='muted'>{verdict}; "
                f"reference {escape(result['reference'])}, amount {escape(result['amount'])}, "
                f"date gap {result['date_gap_days']} days</span>")
    if kind == "proposal_made":
        lines = ", ".join(short(x) for x in data["line_ids"]) or "no line"
        return f"<b>Proposal</b> ({escape(data['system'])}): {escape(data['action'])} {escape(lines)} <span class='muted'>{escape(data['reason'])}</span>"
    if kind == "stability_rerun_started":
        rival = f", rival {escape(short(data['rival']))}" if data.get("rival") else ""
        return f"<b>Stability rerun</b> ({escape(data['kind'])}{rival}) <span class='muted'>{len(data['renamed'])} lines renamed</span>"
    if kind == "stability_checked":
        word = "<span class='ok'>same decision</span>" if data["agrees"] else "<span class='no'>decision changed</span>"
        return f"<b>Stability check</b> ({escape(data['kind'])}): {word}"
    if kind == "gate_checked":
        marks = ", ".join(f"<span class='{'ok' if c['passed'] else 'no'}'>{escape(c['check'])}</span>" for c in data["checks"])
        word = "allowed" if data["allowed"] else "refused"
        return f"<b>Evidence gate</b> {word}: {marks}"
    if kind == "decision_recorded":
        lines = ", ".join(short(x) for x in data["line_ids"])
        return f"<b>Decision</b>: {escape(data['action'])} {escape(lines)} <span class='muted'>{escape(data['reason'])}</span>"
    return escape(kind)


def case_detail(case: dict, events: list[dict], decision: dict, answer: dict) -> str:
    comparisons = {e["data"]["result"]["line"]: e["data"]["result"] for e in events
                   if e["event_type"] == "tool_called" and e["data"]["tool"] == "compare_records"}
    gates = [e["data"] for e in events if e["event_type"] == "gate_checked"]
    excluded = gates[0]["excluded_rivals"] if gates else {}
    target = case["target"]
    rows = [f"<tr class='target'><td>{escape(target['txn_id'])}</td><td>ledger {escape(target['type'])}</td>"
            f"<td>{escape(target['processor_ref'] or '')}</td><td>{escape(target['order_id'] or '')}</td>"
            f"<td class='n'>{money(target['amount_minor'])}</td><td></td><td></td>"
            f"<td>{escape(target['currency'])}</td><td>{escape(target['created_date'])}</td><td></td><td></td></tr>"]
    for line in case["candidates"]:
        locator, tags = line["locator"], []
        if locator in decision["line_ids"]:
            tags.append("<span class='tag chosen'>chosen</span>")
        if locator in answer["gold_ids"]:
            tags.append("<span class='tag answer'>answer</span>")
        result = comparisons.get(locator)
        fit = "" if result is None else ("fits" if result["consistent"] else "does not fit")
        note = escape(excluded.get(locator, ""))
        rows.append(f"<tr><td>{escape(line['line_id'])} {' '.join(tags)}</td><td>{escape(line['line_type'])}</td>"
                    f"<td>{escape(line['processor_txn_ref'] or '')}</td><td>{escape(line['merchant_ref'] or '')}</td>"
                    f"<td class='n'>{money(line['gross_amount_minor'])}</td><td class='n'>{money(line['fee_amount_minor'])}</td>"
                    f"<td class='n'>{money(line['net_amount_minor'])}</td><td>{escape(line['settle_currency'])}</td>"
                    f"<td>{escape(line['sales_date'])}</td><td>{escape(line['payout_id'] or 'unpaid')}</td>"
                    f"<td class='why'>{fit}<div class='muted'>{note}</div></td></tr>")
    table = ("<div class='scroll'><table><tr><th>Record</th><th>Type</th><th>Processor ref</th><th>Order ref</th><th class='n'>Gross</th>"
             "<th class='n'>Fee</th><th class='n'>Net</th><th>Cur.</th><th>Date</th><th>Payout</th><th>Comparison</th></tr>"
             + "".join(rows) + "</table></div>")
    steps = "".join(f"<li>{describe_event(event)}</li>" for event in events)
    expected = f"{answer['gold_action']} {', '.join(short(x) for x in answer['gold_ids'])}"
    return (f"<div class='case'><p class='muted'>Correct action: {escape(expected)}</p>{table}"
            f"<p class='muted'>Audit trail, {len(events)} events</p><ol class='trail'>{steps}</ol></div>")


def run_page(run_dir: Path, cases_dir: Path, truth_dir: Path) -> tuple[str, dict]:
    summary = json.loads((run_dir / "summary.json").read_text())
    info, overall = summary["run"], summary["overall"]
    decisions = [json.loads(x) for x in (run_dir / "decisions.jsonl").read_text().splitlines()]
    case_rows, shown_correct = [], 0
    for decision in decisions:
        answer = json.loads((truth_dir / f"{decision['case_id']}.json").read_text())
        result = outcome(decision, answer)
        if result == "correct_auto":
            shown_correct += 1
            if shown_correct > CORRECT_SHOWN:
                continue
        case = json.loads((cases_dir / f"{decision['case_id']}.json").read_text())
        events = read_events(run_dir / "traces" / f"{decision['case_id']}.jsonl")
        lines = ", ".join(short(x) for x in decision["line_ids"])
        case_rows.append(
            f"<details data-outcome='{result}'><summary><span class='id'>{decision['case_id']}</span>"
            f"<span class='kind'>{escape(answer['difficulty'])}</span>"
            f"<span><span class='dot {result}'></span>{OUTCOME_LABELS[result]}</span>"
            f"<span class='muted'>{escape(decision['action'])} {escape(lines)}</span></summary>"
            f"{case_detail(case, events, decision, answer)}</details>")
    stats = "".join(f"<div class='stat'><b>{value}</b><span>{label}</span></div>" for value, label in [
        (overall["cases"], "cases"), (overall["automated"], "decided automatically"),
        (overall["unsafe_auto"], "wrong automatic decisions"),
        (f"{overall['automated_error_upper_95'] * 100:.2f}%" if overall["automated"] else "n/a", "95% upper bound on the error rate"),
        (overall["correct_review"] + overall["missed"], "sent to review")])
    by_type = "".join(
        f"<tr><td>{escape(name)}</td><td class='n'>{g['cases']}</td><td class='n'>{g['correct_auto']}</td>"
        f"<td class='n'>{g['unsafe_auto']}</td><td class='n'>{g['correct_review']}</td><td class='n'>{g['missed']}</td></tr>"
        for name, g in summary["by_difficulty"].items())
    audit = "".join(f"<tr><td>{escape(check)}</td><td class='n'>"
                    f"{c['passed']} of {c['applicable']}</td></tr>" if c["applicable"] else
                    f"<tr><td>{escape(check)}</td><td class='n muted'>does not apply</td></tr>"
                    for check, c in summary["audit"].items())
    filters = "".join(f"<button data-outcome='{key}'{' class=on' if key == 'all' else ''}>{label}</button>"
                      for key, label in [("all", "All shown"), *OUTCOME_LABELS.items()])
    hidden = max(0, shown_correct - CORRECT_SHOWN)
    note = f" The other {hidden} correct automatic decisions are left out." if hidden else ""
    body = (f"<p class='sub'><a href='index.html'>All runs</a></p><h1>{escape(info['system'])} on {escape(info['set'])}</h1>"
            f"<p class='sub'>Code version {escape(info['code_version'])}</p><div class='stats'>{stats}</div>"
            "<h2>By difficulty</h2><table><tr><th>Difficulty</th><th class='n'>Cases</th><th class='n'>Correct auto</th>"
            f"<th class='n'>Wrong auto</th><th class='n'>Correct review</th><th class='n'>Missed</th></tr>{by_type}</table>"
            f"<h2>Audit checks</h2><table><tr><th>Check</th><th class='n'>Trails passing</th></tr>{audit}</table>"
            f"<h2>Cases</h2><p class='muted'>Open a case to see its records and audit trail.{note}</p>"
            f"<div class='filters'>{filters}</div>{''.join(case_rows)}")
    return page(f"{info['system']} on {info['set']}", body, FILTER_SCRIPT), summary


SET_ORDER = ["pilot18", "dev225", "dev900", "natural500", "natural5000"]
SYSTEM_ORDER = ["rules", "greedy", "greedy+repeat", "greedy+shuffle", "greedy+swap", "greedy+gate", "greedy+swap+gate"]

INDEX_SCRIPT = """
function applyFilters() {
  var on = function (group) {
    return Array.from(document.querySelectorAll('input[data-group=' + group + ']:checked')).map(function (b) { return b.value; });
  };
  var sets = on('set'), systems = on('system');
  document.querySelectorAll('tr[data-set]').forEach(function (row) {
    row.style.display = sets.includes(row.dataset.set) && systems.includes(row.dataset.system) ? '' : 'none';
  });
}
document.querySelectorAll('input[data-group]').forEach(function (box) { box.addEventListener('change', applyFilters); });
"""

COLUMN_NOTES = [
    ("Automatic", "cases the system decided itself (match or no match); the share of all cases is the coverage"),
    ("Wrong automatic", "automatic decisions that differ from the RecBench answer, or that automated a case needing a person"),
    ("Error bound", "with 95% confidence, the true error rate of the automatic decisions is at most this; it shrinks as more automatic decisions are scored"),
    ("Reviewed, needed", "sent to a person, and that was the right call (the case is genuinely ambiguous, or the answer was not offered)"),
    ("Reviewed, answerable", "sent to a person although the evidence gave the answer: lost coverage, not an error"),
    ("Checklist", "trails where a reviewer can follow the decision: reason stated, comparisons logged, every fitting rival ruled out with a reason"),
]


def order(name: str, known: list[str]) -> int:
    return known.index(name) if name in known else len(known)


def index_page(summaries: list[tuple[str, dict]]) -> str:
    summaries = sorted(summaries, key=lambda item: (order(item[1]["run"]["set"], SET_ORDER), item[1]["run"]["set"],
                                                    order(item[1]["run"]["system"], SYSTEM_ORDER), item[1]["run"]["system"]))
    rows = []
    for name, s in summaries:
        run, overall = s["run"], s["overall"]
        bound = overall["automated_error_upper_95"]
        rows.append(
            f"<tr data-set='{escape(run['set'])}' data-system='{escape(run['system'])}'>"
            f"<td><a href='{name}.html'>{escape(run['system'])}</a></td><td>{escape(run['set'])}</td>"
            f"<td class='n'>{overall['cases']}</td>"
            f"<td class='n'>{overall['automated']} <span class='muted'>({overall['coverage'] * 100:.0f}%)</span></td>"
            f"<td class='n'>{overall['unsafe_auto']}</td>"
            f"<td class='n'>{'' if bound is None else format(bound * 100, '.2f') + '%'}</td>"
            f"<td class='n'>{overall['correct_review']}</td><td class='n'>{overall['missed']}</td>"
            f"<td class='n'>{s['audit']['understandable']['passed']} of {overall['cases']}</td></tr>")

    def boxes(group: str, values: list[str]) -> str:
        return "".join(f"<label><input type='checkbox' data-group='{group}' value='{escape(v)}' checked> {escape(v)}</label>"
                       for v in values)

    sets = sorted({s["run"]["set"] for _, s in summaries}, key=lambda v: (order(v, SET_ORDER), v))
    systems = sorted({s["run"]["system"] for _, s in summaries}, key=lambda v: (order(v, SYSTEM_ORDER), v))
    notes = "".join(f"<tr><td>{escape(column)}</td><td class='muted'>{escape(text)}</td></tr>" for column, text in COLUMN_NOTES)
    body = ("<h1>Runs</h1><p class='sub'>Development cases from RecBench. Each row opens the run's cases and trails.</p>"
            f"<div class='pick'><span class='muted'>Sets</span>{boxes('set', sets)}</div>"
            f"<div class='pick'><span class='muted'>Systems</span>{boxes('system', systems)}</div>"
            "<table><tr><th>System</th><th>Set</th><th class='n'>Cases</th><th class='n'>Automatic</th>"
            "<th class='n'>Wrong automatic</th><th class='n'>Error bound (95%)</th><th class='n'>Reviewed, needed</th>"
            "<th class='n'>Reviewed, answerable</th><th class='n'>Checklist</th></tr>"
            f"{''.join(rows)}</table><h2>Columns</h2><table>{notes}</table>")
    return page("Runs", body, INDEX_SCRIPT)


def main() -> None:
    parser = argparse.ArgumentParser(description="write static pages for scored runs")
    parser.add_argument("run_dirs", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, default=Path("output/viewer"))
    parser.add_argument("--cases-dir", type=Path, default=Path("data/cases"))
    parser.add_argument("--truth-dir", type=Path, default=Path("private/truth"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    summaries = []
    for run_dir in args.run_dirs:
        info = json.loads((run_dir / "run.json").read_text())
        html, summary = run_page(run_dir, args.cases_dir / info["set"], args.truth_dir / info["set"])
        (args.out / f"{run_dir.name}.html").write_text(html)
        summaries.append((run_dir.name, summary))
    (args.out / "index.html").write_text(index_page(summaries))
    print(f"{len(summaries)} runs written to {args.out}/index.html")


if __name__ == "__main__":
    main()
