# llm+repeat on pilot18

Code version 06499a3, 18 cases.

| | Value |
|---|---|
| Decided automatically | 16 (coverage 0.8889) |
| Correct automatic decisions | 16 (selective accuracy 1.0) |
| Unsafe automatic decisions | 0 (95% upper bound on the error rate 0.1936) |
| Correctly sent to review | 2 |
| Sent to review although answerable | 0 |
| Mean tool calls per case | 9.61 |
| Model tokens (input / output) | 300733 / 33281, 3.28 turns per case |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 2 | 0 | 0 | 2 | 0 |
| date_shifted | 2 | 2 | 0 | 0 | 0 |
| duplicate | 2 | 2 | 0 | 0 | 0 |
| exact | 2 | 2 | 0 | 0 | 0 |
| fee_net | 2 | 2 | 0 | 0 | 0 |
| fx | 2 | 2 | 0 | 0 | 0 |
| missing_ref | 2 | 2 | 0 | 0 | 0 |
| one_to_many | 2 | 2 | 0 | 0 | 0 |
| unmatched | 2 | 2 | 0 | 0 | 0 |

| Audit check | Trails passing |
|---|---|
| chain_valid | 18 of 18 |
| decision_in_trail | 18 of 18 |
| citations_retrieved | 18 of 18 |
| gate_replayed | does not apply |
| decision_follows | 18 of 18 |
| reason_stated | 18 of 18 |
| evidence_logged | 17 of 18 |
| rivals_ruled_out | 14 of 16 |
| understandable | 15 of 18 |
