# greedy+shuffle on dev900

Code version 2fb6f67, 900 cases.

| | Value |
|---|---|
| Decided automatically | 804 (coverage 0.8933) |
| Correct automatic decisions | 705 (selective accuracy 0.8769) |
| Unsafe automatic decisions | 99 (95% upper bound on the error rate 0.1477) |
| Correctly sent to review | 41 |
| Sent to review although answerable | 55 |
| Mean tool calls per case | 15.1 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 100 | 0 | 59 | 41 | 0 |
| date_shifted | 100 | 100 | 0 | 0 | 0 |
| duplicate | 100 | 19 | 28 | 0 | 53 |
| exact | 100 | 100 | 0 | 0 | 0 |
| fee_net | 100 | 100 | 0 | 0 | 0 |
| fx | 100 | 100 | 0 | 0 | 0 |
| missing_ref | 100 | 94 | 6 | 0 | 0 |
| one_to_many | 100 | 92 | 6 | 0 | 2 |
| unmatched | 100 | 100 | 0 | 0 | 0 |

Audit trails: 900 of 900 hash chains verify, 900 record the scored decision, and in 900 every cited line was returned by a tool.
