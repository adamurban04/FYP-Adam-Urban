# greedy+gate on dev225

Code version fe4d07c, 225 cases.

| | Value |
|---|---|
| Decided automatically | 190 (coverage 0.8444) |
| Correct automatic decisions | 190 (selective accuracy 1.0) |
| Unsafe automatic decisions | 0 (95% upper bound on the error rate 0.0198) |
| Correctly sent to review | 25 |
| Sent to review although answerable | 10 |
| Mean tool calls per case | 7.56 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 25 | 0 | 0 | 25 | 0 |
| date_shifted | 25 | 25 | 0 | 0 | 0 |
| duplicate | 25 | 16 | 0 | 0 | 9 |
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
| gate_replayed | 225 of 225 |
| decision_follows | 225 of 225 |
| reason_stated | 225 of 225 |
| evidence_logged | 225 of 225 |
| rivals_ruled_out | 190 of 190 |
| understandable | 225 of 225 |
