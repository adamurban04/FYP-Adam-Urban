# greedy+shuffle on natural5000

Code version c593cd5, 5000 cases.

| | Value |
|---|---|
| Decided automatically | 4983 (coverage 0.9966) |
| Correct automatic decisions | 4971 (selective accuracy 0.9976) |
| Unsafe automatic decisions | 12 (95% upper bound on the error rate 0.0042) |
| Correctly sent to review | 6 |
| Sent to review although answerable | 11 |
| Mean tool calls per case | 15.12 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 9 | 0 | 3 | 6 | 0 |
| date_shifted | 101 | 101 | 0 | 0 | 0 |
| duplicate | 15 | 0 | 6 | 0 | 9 |
| exact | 2392 | 2392 | 0 | 0 | 0 |
| fee_net | 1230 | 1230 | 0 | 0 | 0 |
| fx | 1157 | 1157 | 0 | 0 | 0 |
| missing_ref | 43 | 40 | 2 | 0 | 1 |
| one_to_many | 43 | 41 | 1 | 0 | 1 |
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
| rivals_ruled_out | 4954 of 4983 |
| understandable | 4971 of 5000 |
