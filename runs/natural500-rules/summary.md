# rules on natural500

Code version fe4d07c, 500 cases.

| | Value |
|---|---|
| Decided automatically | 299 (coverage 0.598) |
| Correct automatic decisions | 299 (selective accuracy 1.0) |
| Unsafe automatic decisions | 0 (95% upper bound on the error rate 0.0127) |
| Correctly sent to review | 2 |
| Sent to review although answerable | 199 |
| Mean tool calls per case | 8.16 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 2 | 0 | 0 | 2 | 0 |
| date_shifted | 10 | 0 | 0 | 0 | 10 |
| duplicate | 2 | 0 | 0 | 0 | 2 |
| exact | 247 | 240 | 0 | 0 | 7 |
| fee_net | 126 | 0 | 0 | 0 | 126 |
| fx | 107 | 59 | 0 | 0 | 48 |
| missing_ref | 3 | 0 | 0 | 0 | 3 |
| one_to_many | 3 | 0 | 0 | 0 | 3 |

| Audit check | Trails passing |
|---|---|
| chain_valid | 500 of 500 |
| decision_in_trail | 500 of 500 |
| citations_retrieved | 500 of 500 |
| gate_replayed | does not apply |
| decision_follows | 500 of 500 |
| reason_stated | 500 of 500 |
| evidence_logged | 500 of 500 |
| rivals_ruled_out | 299 of 299 |
| understandable | 500 of 500 |
