# greedy+swap on dev225

Code version c593cd5, 225 cases.

| | Value |
|---|---|
| Decided automatically | 176 (coverage 0.7822) |
| Correct automatic decisions | 174 (selective accuracy 0.9886) |
| Unsafe automatic decisions | 2 (95% upper bound on the error rate 0.0405) |
| Correctly sent to review | 23 |
| Sent to review although answerable | 26 |
| Mean tool calls per case | 15.12 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 25 | 0 | 2 | 23 | 0 |
| date_shifted | 25 | 25 | 0 | 0 | 0 |
| duplicate | 25 | 0 | 0 | 0 | 25 |
| exact | 25 | 25 | 0 | 0 | 0 |
| fee_net | 25 | 25 | 0 | 0 | 0 |
| fx | 25 | 25 | 0 | 0 | 0 |
| missing_ref | 25 | 25 | 0 | 0 | 0 |
| one_to_many | 25 | 24 | 0 | 0 | 1 |
| unmatched | 25 | 25 | 0 | 0 | 0 |

| Audit check | Trails passing |
|---|---|
| chain_valid | 225 of 225 |
| decision_in_trail | 225 of 225 |
| citations_retrieved | 225 of 225 |
| gate_replayed | does not apply |
| decision_follows | 225 of 225 |
| reason_stated | 225 of 225 |
| evidence_logged | 225 of 225 |
| rivals_ruled_out | 174 of 176 |
| understandable | 223 of 225 |
