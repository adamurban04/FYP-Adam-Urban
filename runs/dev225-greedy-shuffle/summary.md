# greedy+shuffle on dev225

Code version c593cd5, 225 cases.

| | Value |
|---|---|
| Decided automatically | 196 (coverage 0.8711) |
| Correct automatic decisions | 182 (selective accuracy 0.9286) |
| Unsafe automatic decisions | 14 (95% upper bound on the error rate 0.1163) |
| Correctly sent to review | 16 |
| Sent to review although answerable | 13 |
| Mean tool calls per case | 15.12 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 25 | 0 | 9 | 16 | 0 |
| date_shifted | 25 | 25 | 0 | 0 | 0 |
| duplicate | 25 | 8 | 5 | 0 | 12 |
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
| rivals_ruled_out | 174 of 196 |
| understandable | 203 of 225 |
