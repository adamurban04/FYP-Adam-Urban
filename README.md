# Auditable financial reconciliation

Final Year Project, BSc Computer Systems, University of Limerick  
Adam Urban · Supervisor: Meghana Kshirsagar

Reconciliation matches a company's own ledger against what its payment processors and banks report. Most records match on simple rules. The rest become exceptions that a person has to investigate. This project builds an agent that investigates those exceptions with deterministic, read-only tools, records every step it takes, and hands the case to a human reviewer when the evidence does not separate the candidates. A software **evidence gate**, not the proposing system, decides whether a proposal may be applied automatically.

## Status (December 2026)

| Part | State |
|---|---|
| Exact money handling (whole minor units, no floating point in amount checks) | built, tested |
| RecBench download pinned to one revision, every file checked against its sha256 | built, tested |
| Case builder for ledger to settlement-line exceptions, answers kept separately | built, tested |
| Three read-only tools, every call written to a hash-chained audit trail | built, tested |
| Rules baseline and a naive greedy proposer | built, tested |
| Evidence gate | built, tested |
| Stability controls: rerun with the closest rival swapped in, an unchanged repeat, a random shuffle | built, tested, run |
| Scoring with deferral, trail replay and a fixed understandability checklist | built, tested |
| Proposer driven by a language model (API or local backend), same tools and controls | built, tested, first pilot run (18 cases) |
| Static viewer for runs and trails (development view only) | built |
| Reopening a decision when a competing record arrives later | not built |
| PostgreSQL persistence, API, review screen | not built (draft schema in `design/`) |

109 unit tests run on Python 3.10 and 3.12 on every push.

## How a case is decided

```mermaid
flowchart LR
    A[RecBench parquet files] --> B[case builder]
    B --> C[case file: target transaction,<br/>candidate lines, other claimants]
    B --> D[answer file, kept separately]
    C --> E[read-only tools]
    E --> F[proposer: rules, greedy<br/>or language model]
    F --> S{stability rerun<br/>optional}
    S --> G{evidence gate}
    G -- all checks pass --> H[automatic match / no match]
    G -- any check fails --> I[human review]
    S -- decision changed --> I
    E -. every call .-> J[(hash-chained audit trail)]
    F -. proposal .-> J
    S -. rerun and result .-> J
    G -. every check .-> J
    H --> K[scoring against the answers]
    I --> K
    D --> K
```

1. **Case.** One ledger transaction plus a pool of candidate settlement lines. The pool holds every nearby line the comparator cannot rule out, padded with the closest lines it can rule out, sorted by id so position says nothing about the answer. For each candidate line, the case also lists other ledger transactions that could claim it.
2. **Tools.** `find_candidates`, `get_record` (for a line, also its other claimants) and `compare_records`. A system can learn about a case only through these, and each call and its result is appended to the case's audit trail.
3. **Comparator.** Deterministic checks of processor, entity, currency, line type, date gap (at most 2 days), reference link (processor reference, part of a split capture, order reference, truncated order reference, none, or conflicting) and amount (equal gross, net after a plausible fee, or converted net at the published rate).
4. **Proposers.** `rules` matches only one line with the same processor reference, amount and date, and nothing else. `greedy` is deliberately naive: it always takes the best-fitting line and breaks ties at random, so it stands in for an over-confident model while the controls are tested. `llm` is a language model that uses the same three tools and submits a decision with a reason; every model turn is logged.
5. **Evidence gate.** Before anything is automated, the gate re-derives every check from the case records:
   - the proposed lines were offered and actually retrieved;
   - each line fits and the amounts reconcile;
   - every other line that fits at least as well is ruled out by a stated reason (an unpaid copy of the proposed line, or a line that belongs more strongly to another transaction);
   - no other ledger transaction has an equally good claim.

   A "no match" needs every line ruled out and no unlinked lines that add up to the amount. If any check fails, the case goes to review, and the gate's working is written to the trail.
6. **Stability control** (optional, `+swap`). The proposer runs again on a copy of the case in which the proposed line and its closest fitting rival have exchanged ids and positions. The evidence inside each line is unchanged, so a proposer that decides from evidence gives the same answer. If the answer changes, the case goes to review. `+repeat` (same case again) and `+shuffle` (every line takes a random other id) are the comparison arms.

## Dataset

[RecBench](https://huggingface.co/datasets/end-close/recbench) (End Close, 2026; synthetic; CC BY 4.0), small tier: about 1 million ledger transactions and 1 million processor settlement lines over 2025, with the true link for every record and a difficulty label for every ledger transaction. This project uses the ledger to settlement-line pairing.

- **Development cases** come only from ledger transactions created before 1 October 2025. October to December is held back for the final evaluation, because the comparator tolerances and the gate were designed while looking at development cases.
- **`dev225`** and **`dev900`**: 25 or 100 cases of each of the nine difficulty types. Hard types are over-sampled on purpose, so every type can be scored.
- **`natural500`** and **`natural5000`**: RecBench's natural mix, mostly easy, showing what a typical day looks like.
- **`pilot18`**: two cases of each type, copied from `dev225`, for the first language-model runs.

The deterministic systems cost nothing to run, so they use the larger sets: the more automatic decisions are scored without an error, the tighter the bound on the error rate. Model runs, where every case costs, start small.

## Results so far (development cases)

The tables below come from the deterministic proposers. The first language-model run follows them.

**dev900** (100 cases of each type)

| System | Automated | Wrong automated | 95% upper bound on the error rate | Correctly sent to review | Sent to review although answerable |
|---|---|---|---|---|---|
| rules | 159 (coverage 0.18) | 0 | 2.4% | 100 | 641 |
| greedy | 900 (1.00) | **164** | 20.9% | 0 | 0 |
| greedy + gate | 727 (0.81) | **0** | **0.53%** | 100 | 73 |

| Difficulty (100 each) | rules: correct auto | greedy: correct / wrong | greedy + gate: correct / wrong / reviewed |
|---|---|---|---|
| exact | 96 | 100 / 0 | 100 / 0 / 0 |
| fee_net | 0 | 100 / 0 | 100 / 0 / 0 |
| fx | 63 | 100 / 0 | 100 / 0 / 0 |
| date_shifted | 0 | 100 / 0 | 100 / 0 / 0 |
| missing_ref | 0 | 94 / 6 | 86 / 0 / 14 |
| one_to_many | 0 | 92 / 8 | 92 / 0 / 8 |
| duplicate | 0 | 50 / 50 | 49 / 0 / 51 |
| unmatched | 0 | 100 / 0 | 100 / 0 / 0 |
| ambiguous (correct action: review) | 0 (100 reviewed) | 0 / 100 | 0 / 0 / 100 |

**Stability controls on dev900**, each in front of the same greedy proposer:

| Control | Automated | Wrong automated | Ambiguous cases caught (of 100) |
|---|---|---|---|
| none | 900 | 164 | 0 |
| repeat (same case again) | 900 | 164 | 0 |
| shuffle (random ids) | 804 | 99 | 41 |
| **swap (closest rival)** | 698 | **12** | **93** |
| gate | 727 | 0 | 100 |
| swap + gate | 678 | 0 | 100 |

The swap needs no hand-written rule: it only asks whether the decision survives a change of names. It catches greedy's coin flips, which is also why it sends every duplicate to review, including the half greedy happened to get right. The 12 it lets through are cases where greedy is consistently wrong for a reason (a small date or amount preference); swapping names cannot expose those, and the gate catches them because another ledger transaction claims the same line. A repeat catches nothing here because greedy is deterministic; for a language model, it measures plain run-to-run variation.

**natural5000** (typical mix)

| System | Automated | Wrong automated | 95% upper bound on the error rate |
|---|---|---|---|
| rules | 3,078 (coverage 0.62) | 0 | 0.12% |
| greedy | 5,000 (1.00) | 24 | 0.71% |
| greedy + gate | 4,973 (0.99) | **0** | **0.08%** |

`dev225` and `natural500` give the same picture on fewer cases; all runs are in [runs/](runs/).

**First language-model run (pilot18, Claude Haiku 5.5 through the API)**

Two cases of each type, copied from `dev225`, so the greedy rows are the same 18 cases.

| System | Automated | Wrong automated | Ambiguous sent to review (of 2) | Answerable sent to review | Model tokens (input / output) | Cost |
|---|---|---|---|---|---|---|
| greedy | 18 | **2** | 0 | 0 | | |
| greedy + gate | 16 | 0 | 2 | 0 | | |
| greedy + swap + gate | 14 | 0 | 2 | **2** | | |
| llm alone (run twice, `llm+repeat`) | 16 | **0** | 2 | 0 | 300,733 / 33,281 | about $0.05 |
| llm + gate | 16 | 0 | 2 | 0 | 167,978 / 19,114 | about $0.03 |
| llm + swap + gate | 16 | 0 | 2 | **0** | 293,996 / 34,053 | about $0.05 |

The model used about 3 turns and 5 tool calls per case. Without a gate, greedy automates both ambiguous cases wrongly; the model sends them to review itself, in one of them naming the competing ledger transaction. With the gate, both proposers reach 16 correct decisions on these 18 cases, because greedy happens to pick the right copy of both duplicates here. The swap separates them: greedy's duplicate picks are coin flips and go to review, while the model's rest on evidence (one copy has no payout) and survive the swap. No model decision changed under the swap or when the case was run again. Two findings: in a first test the model cited a line as `L213-0001707` instead of `settlement_lines:L213-0001707` and the gate refused it, so the submit tool now states the format and returns malformed ids to the model; and in one no-match trail the model ruled lines out from the candidate list without comparing each one, which the checklist flags although the gate agreed. Eighteen cases are a pilot: none wrong out of 16 automated only bounds the error rate at 19%.

**What this shows so far.** The rules never make a wrong automatic decision, but leave most exceptions to a person. A proposer that always commits resolves almost everything but is wrong on every genuinely ambiguous case and on half of the duplicates. With the evidence gate in front of it, none of those wrong decisions got through in 5,700 automatic decisions across dev900 and natural5000, while most of the coverage is kept. The first model run suggests a language-model proposer can make the same safe decisions from evidence rather than by chance, so it keeps them under the swap, and the open question is whether that holds on the full sets. These numbers are on development data that informed the design; the held-out evaluation comes later.

## Auditability: definition and measures

A decision is auditable when a reviewer can check it without trusting the system that made it.

| Property | Measure | State |
|---|---|---|
| Traceable to source | every cited record resolves to one row of the source tables (`table:id` locators) and was returned by a tool in that run | measured: all trails, all runs |
| Complete, tamper-evident record | every tool call, model turn, proposal, stability rerun, gate check and decision is in a hash-chained trail; share of trails that verify against the stored head | measured: all trails, all runs |
| Re-derivable | the gate's verdict is recomputed from the case file and the records the trail shows were retrieved, and the recorded decision must follow from the logged steps | measured: every gated trail replays (900 of 900 on dev900, 5,000 of 5,000 on natural5000) |
| Understandable | fixed checklist on every trail: reason stated; comparisons behind the decision logged; for an automatic decision, every other fitting line ruled out with a stated reason (automatic proxy, no human participants) | measured: all gated trails pass; greedy alone fails on 213 of 900 dev900 trails, where a fitting rival is left unexplained |

The trail is tamper-evident, not tamper-proof. Edits or truncation show up when the trail is checked against a separately kept head hash, but whoever controls that head could rewrite everything.

## Reproduce the results

`reproduce.ipynb` rebuilds every result above from the public data and checks it against the committed runs:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[data,notebook]"
.venv/bin/jupyter lab reproduce.ipynb                             # then Run > Run All Cells
```

It downloads RecBench at a pinned revision, builds the case sets with seed 4242 and checks that they are byte-identical to the ones used here, runs the seven deterministic systems on the four case sets, and compares every summary with the one in `runs/`. The model runs cannot be repeated exactly, so their full audit trails are committed (`runs/pilot18-haiku-*/traces/`) and the notebook re-scores them without calling the model. New results go to `output/reproduce/`.

## Run it

Python 3.10 or later.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[data]"
.venv/bin/python -m unittest discover -s tests -t .

.venv/bin/python scripts/fetch_recbench.py                       # 68 MB, checked against sha256
.venv/bin/python -m recon.benchmark.cases --set dev225 --seed 4242
.venv/bin/python -m recon.run --set dev225 --system greedy+gate --run-name my-run
.venv/bin/python -m recon.benchmark.scoring runs/my-run
.venv/bin/python -m recon.benchmark.viewer runs/my-run          # then open output/viewer/index.html
```

Controls are added to a proposer with `+`, for example `greedy+swap+gate`. A model run names its backend:

```bash
.venv/bin/pip install -e ".[llm]"                                # only for the API backend
.venv/bin/python -m recon.benchmark.cases --set pilot18          # copied from dev225
.venv/bin/python -m recon.run --set pilot18 --system llm+gate --model anthropic:claude-haiku-5-5 --run-name pilot18-haiku-gate
.venv/bin/python -m recon.run --set pilot18 --system llm+gate --model ollama:qwen3:4b --run-name pilot18-qwen-gate
```

Case files go to `data/cases/` and answers to `private/truth/`; neither is committed. Decision-side code (`recon/*.py`) cannot import the benchmark package or mention the answer tables, and `tests/test_boundaries.py` fails if it does. Each run folder keeps `run.json` (system, set, code version), `decisions.jsonl` and the scored `summary.md`. The full audit trails stay local, except for the model runs.

The original starter, with four hand-checked EUR cases and the first local audit chain, still runs:

```bash
PYTHONPATH=src python3 demo.py --out output/demo
```

## Layout

- `src/recon/core.py`: the starter: exact money conversion, strict matching, the hash-chained audit file
- `src/recon/records.py`, `compare.py`: RecBench records and the deterministic comparator
- `src/recon/tools.py`, `systems.py`, `llm.py`, `gate.py`, `stability.py`, `run.py`: tools, proposers, model proposer, evidence gate, stability controls, runner
- `src/recon/benchmark/`: evaluator side: loading RecBench, building cases, scoring, trail replay and checklist, viewer
- `scripts/fetch_recbench.py`: dataset download and checks
- `reproduce.ipynb`: rebuilds and checks every committed result
- `runs/`: committed results; `docs/`: design notes and example trails; `design/`: draft database schema and tool contracts

## Next

1. Language-model runs on the full `dev225` (cases in parallel to keep the run time down), a second model through the local backend, and the shuffle arm for the model.
2. Reopening a decision when a competing record arrives later.
3. Held-out evaluation on October to December 2025, then PostgreSQL persistence, an API and the review screen.
