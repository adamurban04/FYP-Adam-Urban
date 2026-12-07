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
| Scoring (correctness with deferral) and automatic audit-trail checks | built, tested |
| Proposer driven by a language model | not built |
| Stability control (rerun with the closest rival swapped in) and reopening | designed, not built |
| PostgreSQL persistence, API, review screen | not built (draft schema in `design/`) |

78 unit tests run on Python 3.10 and 3.12 on every push.

## How a case is decided

```mermaid
flowchart LR
    A[RecBench parquet files] --> B[case builder]
    B --> C[case file: target transaction,<br/>candidate lines, other claimants]
    B --> D[answer file, kept separately]
    C --> E[read-only tools]
    E --> F[proposer: rules or greedy]
    F --> G{evidence gate}
    G -- all checks pass --> H[automatic match / no match]
    G -- any check fails --> I[human review]
    E -. every call .-> J[(hash-chained audit trail)]
    F -. proposal .-> J
    G -. every check .-> J
    H --> K[scoring against the answers]
    I --> K
    D --> K
```

1. **Case.** One ledger transaction plus a pool of candidate settlement lines. The pool holds every nearby line the comparator cannot rule out, padded with the closest lines it can rule out, sorted by id so position says nothing about the answer. For each candidate line, the case also lists other ledger transactions that could claim it.
2. **Tools.** `find_candidates`, `get_record` (for a line, also its other claimants) and `compare_records`. A system can learn about a case only through these, and each call and its result is appended to the case's audit trail.
3. **Comparator.** Deterministic checks of processor, entity, currency, line type, date gap (at most 2 days), reference link (processor reference, part of a split capture, order reference, truncated order reference, none, or conflicting) and amount (equal gross, net after a plausible fee, or converted net at the published rate).
4. **Proposers.** `rules` matches only one line with the same processor reference, amount and date, and nothing else. `greedy` is deliberately naive: it always takes the best-fitting line and breaks ties at random, so it stands in for an over-confident model while the gate is tested.
5. **Evidence gate.** Before anything is automated, the gate re-derives every check from the case records:
   - the proposed lines were offered and actually retrieved;
   - each line fits and the amounts reconcile;
   - every other line that fits at least as well is ruled out by a stated reason (an unpaid copy of the proposed line, or a line that belongs more strongly to another transaction);
   - no other ledger transaction has an equally good claim.

   A "no match" needs every line ruled out and no unlinked lines that add up to the amount. If any check fails, the case goes to review, and the gate's working is written to the trail.

## Dataset

[RecBench](https://huggingface.co/datasets/end-close/recbench) (End Close, 2026; synthetic; CC BY 4.0), small tier: about 1 million ledger transactions and 1 million processor settlement lines over 2025, with the true link for every record and a difficulty label for every ledger transaction. This project uses the ledger to settlement-line pairing.

- **Development cases** come only from ledger transactions created before 1 October 2025. October to December is held back for the final evaluation, because the comparator tolerances and the gate were designed while looking at development cases.
- **`dev225`**: 25 cases of each of the nine difficulty types. Hard types are over-sampled on purpose, so every type can be scored.
- **`natural500`**: 500 cases in RecBench's natural mix, mostly easy, showing what a typical day looks like.

## Results so far (development cases, code version fe4d07c)

These come from deterministic proposers only. No language model has been run yet.

**dev225**

| System | Automated | Wrong automated | Correctly sent to review | Sent to review although answerable |
|---|---|---|---|---|
| rules | 40 (coverage 0.18) | 0 | 25 | 160 |
| greedy | 225 (1.00) | **35** | 0 | 0 |
| greedy + gate | 190 (0.84) | **0** (95% upper bound on the error rate 2.0%) | 25 | 10 |

| Difficulty (25 each) | rules: correct auto | greedy: correct / wrong | greedy + gate: correct / wrong / reviewed |
|---|---|---|---|
| exact | 25 | 25 / 0 | 25 / 0 / 0 |
| fee_net | 0 | 25 / 0 | 25 / 0 / 0 |
| fx | 15 | 25 / 0 | 25 / 0 / 0 |
| date_shifted | 0 | 25 / 0 | 25 / 0 / 0 |
| missing_ref | 0 | 25 / 0 | 25 / 0 / 0 |
| one_to_many | 0 | 24 / 1 | 24 / 0 / 1 |
| duplicate | 0 | 16 / 9 | 16 / 0 / 9 |
| unmatched | 0 | 25 / 0 | 25 / 0 / 0 |
| ambiguous (correct action: review) | 0 (25 reviewed) | 0 / 25 | 0 / 0 / 25 |

**natural500**

| System | Automated | Wrong automated |
|---|---|---|
| rules | 299 (coverage 0.60) | 0 |
| greedy | 500 (1.00) | 5 |
| greedy + gate | 494 (0.99) | 0 |

**Audit trails.** In every run, all trails verify: each hash chain is intact up to the head hash stored with the decision, each trail records the scored decision, and every line a decision relies on was returned by a tool in that run. Two example trails are in [docs/](docs/).

**What this shows so far.** The rules never make a wrong automatic decision, but they leave most exceptions to a person. A proposer that always commits to an answer resolves almost everything but is wrong on every genuinely ambiguous case and on a third of the duplicates. With the evidence gate in front of the same proposer, none of those wrong decisions get through, while most of the coverage is kept. The open question is whether a language-model proposer can resolve the remaining reviewed cases without giving up that safety. These numbers are on development data that informed the design; the held-out evaluation comes later.

## Auditability: definition and measures

A decision is auditable when a reviewer can check it without trusting the system that made it.

| Property | Measure | State |
|---|---|---|
| Traceable to source | every cited record resolves to one row of the source tables (`table:id` locators) and was returned by a tool in that run | measured |
| Complete, tamper-evident record | every tool call, proposal, gate check and decision is in a hash-chained trail; share of trails that verify against the stored head | measured |
| Re-derivable | the gate's verdict can be recomputed from the case records alone | built into the gate; replay check planned |
| Understandable | each decision states the distinguishing evidence and why each rival was ruled out, or what is missing; checked with a fixed checklist on a sample of trails (no human participants) | partly built (the gate records rival exclusions) |

The trail is tamper-evident, not tamper-proof. Edits or truncation show up when the trail is checked against a separately kept head hash, but whoever controls that head could rewrite everything.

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
```

Case files go to `data/cases/` and answers to `private/truth/`; neither is committed. Decision-side code (`recon/*.py`) cannot import the benchmark package or mention the answer tables, and `tests/test_boundaries.py` fails if it does. Each run folder keeps `run.json` (system, set, code version), `decisions.jsonl` and the scored `summary.md`. The full trails stay local.

The original starter, with four hand-checked EUR cases and the first local audit chain, still runs:

```bash
PYTHONPATH=src python3 demo.py --out output/demo
```

## Layout

- `src/recon/core.py`: the starter: exact money conversion, strict matching, the hash-chained audit file
- `src/recon/records.py`, `compare.py`: RecBench records and the deterministic comparator
- `src/recon/tools.py`, `systems.py`, `gate.py`, `run.py`: tools, proposers, evidence gate, runner
- `src/recon/benchmark/`: evaluator side: loading RecBench, building cases, scoring
- `scripts/fetch_recbench.py`: dataset download and checks
- `runs/`: committed results; `docs/`: design notes and example trails; `design/`: draft database schema and tool contracts

## Next

1. A proposer driven by a language model (a local open-weight model and an external API model), using the same tools and gate, with cost and steps recorded.
2. The stability control: rerun a proposal with its closest plausible rival swapped in, and withhold automation when the result changes. Compare it with the gate alone, an unchanged repeat, and a random shuffle.
3. Reopening a decision when a competing record arrives later.
4. Held-out evaluation on October to December 2025, then PostgreSQL persistence, an API and the review screen.
