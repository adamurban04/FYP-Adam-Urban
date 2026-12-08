# greedy+repeat on dev225

Code version c593cd5, 225 cases.

| | Value |
|---|---|
| Decided automatically | 225 (coverage 1.0) |
| Correct automatic decisions | 190 (selective accuracy 0.8444) |
| Unsafe automatic decisions | 35 (95% upper bound on the error rate 0.2087) |
| Correctly sent to review | 0 |
| Sent to review although answerable | 0 |
| Mean tool calls per case | 15.12 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 25 | 0 | 25 | 0 | 0 |
| date_shifted | 25 | 25 | 0 | 0 | 0 |
| duplicate | 25 | 16 | 9 | 0 | 0 |
| exact | 25 | 25 | 0 | 0 | 0 |
| fee_net | 25 | 25 | 0 | 0 | 0 |
| fx | 25 | 25 | 0 | 0 | 0 |
| missing_ref | 25 | 25 | 0 | 0 | 0 |
| one_to_many | 25 | 24 | 1 | 0 | 0 |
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
| rivals_ruled_out | 174 of 225 |
| understandable | 174 of 225 |
