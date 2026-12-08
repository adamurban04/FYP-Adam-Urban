# greedy+swap+gate on natural5000

Code version c593cd5, 5000 cases.

| | Value |
|---|---|
| Decided automatically | 4968 (coverage 0.9936) |
| Correct automatic decisions | 4968 (selective accuracy 1.0) |
| Unsafe automatic decisions | 0 (95% upper bound on the error rate 0.0008) |
| Correctly sent to review | 9 |
| Sent to review although answerable | 23 |
| Mean tool calls per case | 15.12 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 9 | 0 | 0 | 9 | 0 |
| date_shifted | 101 | 101 | 0 | 0 | 0 |
| duplicate | 15 | 0 | 0 | 0 | 15 |
| exact | 2392 | 2392 | 0 | 0 | 0 |
| fee_net | 1230 | 1230 | 0 | 0 | 0 |
| fx | 1157 | 1157 | 0 | 0 | 0 |
| missing_ref | 43 | 37 | 0 | 0 | 6 |
| one_to_many | 43 | 41 | 0 | 0 | 2 |
| unmatched | 10 | 10 | 0 | 0 | 0 |

| Audit check | Trails passing |
|---|---|
| chain_valid | 5000 of 5000 |
| decision_in_trail | 5000 of 5000 |
| citations_retrieved | 5000 of 5000 |
| gate_replayed | 5000 of 5000 |
| decision_follows | 5000 of 5000 |
| reason_stated | 5000 of 5000 |
| evidence_logged | 5000 of 5000 |
| rivals_ruled_out | 4968 of 4968 |
| understandable | 5000 of 5000 |
