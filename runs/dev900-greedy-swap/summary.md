# greedy+swap on dev900

Code version 2fb6f67, 900 cases.

| | Value |
|---|---|
| Decided automatically | 698 (coverage 0.7756) |
| Correct automatic decisions | 686 (selective accuracy 0.9828) |
| Unsafe automatic decisions | 12 (95% upper bound on the error rate 0.0298) |
| Correctly sent to review | 93 |
| Sent to review although answerable | 109 |
| Mean tool calls per case | 15.1 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 100 | 0 | 7 | 93 | 0 |
| date_shifted | 100 | 100 | 0 | 0 | 0 |
| duplicate | 100 | 0 | 0 | 0 | 100 |
| exact | 100 | 100 | 0 | 0 | 0 |
| fee_net | 100 | 100 | 0 | 0 | 0 |
| fx | 100 | 100 | 0 | 0 | 0 |
| missing_ref | 100 | 94 | 5 | 0 | 1 |
| one_to_many | 100 | 92 | 0 | 0 | 8 |
| unmatched | 100 | 100 | 0 | 0 | 0 |

Audit trails: 900 of 900 hash chains verify, 900 record the scored decision, and in 900 every cited line was returned by a tool.
