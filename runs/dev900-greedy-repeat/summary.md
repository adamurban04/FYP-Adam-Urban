# greedy+repeat on dev900

Code version c593cd5, 900 cases.

| | Value |
|---|---|
| Decided automatically | 900 (coverage 1.0) |
| Correct automatic decisions | 736 (selective accuracy 0.8178) |
| Unsafe automatic decisions | 164 (95% upper bound on the error rate 0.2088) |
| Correctly sent to review | 0 |
| Sent to review although answerable | 0 |
| Mean tool calls per case | 15.1 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 100 | 0 | 100 | 0 | 0 |
| date_shifted | 100 | 100 | 0 | 0 | 0 |
| duplicate | 100 | 50 | 50 | 0 | 0 |
| exact | 100 | 100 | 0 | 0 | 0 |
| fee_net | 100 | 100 | 0 | 0 | 0 |
| fx | 100 | 100 | 0 | 0 | 0 |
| missing_ref | 100 | 94 | 6 | 0 | 0 |
| one_to_many | 100 | 92 | 8 | 0 | 0 |
| unmatched | 100 | 100 | 0 | 0 | 0 |

| Audit check | Trails passing |
|---|---|
| chain_valid | 900 of 900 |
| decision_in_trail | 900 of 900 |
| citations_retrieved | 900 of 900 |
| gate_replayed | does not apply |
| decision_follows | 900 of 900 |
| reason_stated | 900 of 900 |
| evidence_logged | 900 of 900 |
| rivals_ruled_out | 687 of 900 |
| understandable | 687 of 900 |
