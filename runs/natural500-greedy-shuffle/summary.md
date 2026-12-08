# greedy+shuffle on natural500

Code version c593cd5, 500 cases.

| | Value |
|---|---|
| Decided automatically | 499 (coverage 0.998) |
| Correct automatic decisions | 495 (selective accuracy 0.992) |
| Unsafe automatic decisions | 4 (95% upper bound on the error rate 0.0204) |
| Correctly sent to review | 0 |
| Sent to review although answerable | 1 |
| Mean tool calls per case | 15.12 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 2 | 0 | 2 | 0 | 0 |
| date_shifted | 10 | 10 | 0 | 0 | 0 |
| duplicate | 2 | 0 | 1 | 0 | 1 |
| exact | 247 | 247 | 0 | 0 | 0 |
| fee_net | 126 | 126 | 0 | 0 | 0 |
| fx | 107 | 107 | 0 | 0 | 0 |
| missing_ref | 3 | 2 | 1 | 0 | 0 |
| one_to_many | 3 | 3 | 0 | 0 | 0 |

| Audit check | Trails passing |
|---|---|
| chain_valid | 500 of 500 |
| decision_in_trail | 500 of 500 |
| citations_retrieved | 500 of 500 |
| gate_replayed | does not apply |
| decision_follows | 500 of 500 |
| reason_stated | 500 of 500 |
| evidence_logged | 500 of 500 |
| rivals_ruled_out | 492 of 499 |
| understandable | 493 of 500 |
