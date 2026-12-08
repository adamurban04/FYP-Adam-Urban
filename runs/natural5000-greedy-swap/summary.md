# greedy+swap on natural5000

Code version c593cd5, 5000 cases.

| | Value |
|---|---|
| Decided automatically | 4973 (coverage 0.9946) |
| Correct automatic decisions | 4971 (selective accuracy 0.9996) |
| Unsafe automatic decisions | 2 (95% upper bound on the error rate 0.0015) |
| Correctly sent to review | 9 |
| Sent to review although answerable | 18 |
| Mean tool calls per case | 15.12 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 9 | 0 | 0 | 9 | 0 |
| date_shifted | 101 | 101 | 0 | 0 | 0 |
| duplicate | 15 | 0 | 0 | 0 | 15 |
| exact | 2392 | 2392 | 0 | 0 | 0 |
| fee_net | 1230 | 1230 | 0 | 0 | 0 |
| fx | 1157 | 1157 | 0 | 0 | 0 |
| missing_ref | 43 | 40 | 2 | 0 | 1 |
| one_to_many | 43 | 41 | 0 | 0 | 2 |
| unmatched | 10 | 10 | 0 | 0 | 0 |

| Audit check | Trails passing |
|---|---|
| chain_valid | 5000 of 5000 |
| decision_in_trail | 5000 of 5000 |
| citations_retrieved | 5000 of 5000 |
| gate_replayed | does not apply |
| decision_follows | 5000 of 5000 |
| reason_stated | 5000 of 5000 |
| evidence_logged | 5000 of 5000 |
| rivals_ruled_out | 4954 of 4973 |
| understandable | 4981 of 5000 |
