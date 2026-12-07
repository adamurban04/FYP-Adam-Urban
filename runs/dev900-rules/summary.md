# rules on dev900

Code version 2fb6f67, 900 cases.

| | Value |
|---|---|
| Decided automatically | 159 (coverage 0.1767) |
| Correct automatic decisions | 159 (selective accuracy 1.0) |
| Unsafe automatic decisions | 0 (95% upper bound on the error rate 0.0236) |
| Correctly sent to review | 100 |
| Sent to review although answerable | 641 |
| Mean tool calls per case | 7.73 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 100 | 0 | 0 | 100 | 0 |
| date_shifted | 100 | 0 | 0 | 0 | 100 |
| duplicate | 100 | 0 | 0 | 0 | 100 |
| exact | 100 | 96 | 0 | 0 | 4 |
| fee_net | 100 | 0 | 0 | 0 | 100 |
| fx | 100 | 63 | 0 | 0 | 37 |
| missing_ref | 100 | 0 | 0 | 0 | 100 |
| one_to_many | 100 | 0 | 0 | 0 | 100 |
| unmatched | 100 | 0 | 0 | 0 | 100 |

| Audit check | Trails passing |
|---|---|
| chain_valid | 900 of 900 |
| decision_in_trail | 900 of 900 |
| citations_retrieved | 900 of 900 |
| gate_replayed | does not apply |
| decision_follows | 900 of 900 |
| reason_stated | 900 of 900 |
| evidence_logged | 900 of 900 |
| rivals_ruled_out | 159 of 159 |
| understandable | 900 of 900 |
