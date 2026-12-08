# rules on natural5000

Code version c593cd5, 5000 cases.

| | Value |
|---|---|
| Decided automatically | 3078 (coverage 0.6156) |
| Correct automatic decisions | 3078 (selective accuracy 1.0) |
| Unsafe automatic decisions | 0 (95% upper bound on the error rate 0.0012) |
| Correctly sent to review | 9 |
| Sent to review although answerable | 1913 |
| Mean tool calls per case | 8.18 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 9 | 0 | 0 | 9 | 0 |
| date_shifted | 101 | 0 | 0 | 0 | 101 |
| duplicate | 15 | 0 | 0 | 0 | 15 |
| exact | 2392 | 2328 | 0 | 0 | 64 |
| fee_net | 1230 | 0 | 0 | 0 | 1230 |
| fx | 1157 | 750 | 0 | 0 | 407 |
| missing_ref | 43 | 0 | 0 | 0 | 43 |
| one_to_many | 43 | 0 | 0 | 0 | 43 |
| unmatched | 10 | 0 | 0 | 0 | 10 |

| Audit check | Trails passing |
|---|---|
| chain_valid | 5000 of 5000 |
| decision_in_trail | 5000 of 5000 |
| citations_retrieved | 5000 of 5000 |
| gate_replayed | does not apply |
| decision_follows | 5000 of 5000 |
| reason_stated | 5000 of 5000 |
| evidence_logged | 5000 of 5000 |
| rivals_ruled_out | 3078 of 3078 |
| understandable | 5000 of 5000 |
