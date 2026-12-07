# greedy+swap+gate on dev225

Code version 2fb6f67, 225 cases.

| | Value |
|---|---|
| Decided automatically | 174 (coverage 0.7733) |
| Correct automatic decisions | 174 (selective accuracy 1.0) |
| Unsafe automatic decisions | 0 (95% upper bound on the error rate 0.0216) |
| Correctly sent to review | 25 |
| Sent to review although answerable | 26 |
| Mean tool calls per case | 15.12 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 25 | 0 | 0 | 25 | 0 |
| date_shifted | 25 | 25 | 0 | 0 | 0 |
| duplicate | 25 | 0 | 0 | 0 | 25 |
| exact | 25 | 25 | 0 | 0 | 0 |
| fee_net | 25 | 25 | 0 | 0 | 0 |
| fx | 25 | 25 | 0 | 0 | 0 |
| missing_ref | 25 | 25 | 0 | 0 | 0 |
| one_to_many | 25 | 24 | 0 | 0 | 1 |
| unmatched | 25 | 25 | 0 | 0 | 0 |

Audit trails: 225 of 225 hash chains verify, 225 record the scored decision, and in 225 every cited line was returned by a tool.
