# rules on dev225

Code version fe4d07c, 225 cases.

| | Value |
|---|---|
| Decided automatically | 40 (coverage 0.1778) |
| Correct automatic decisions | 40 (selective accuracy 1.0) |
| Unsafe automatic decisions | 0 (95% upper bound on the error rate 0.0876) |
| Correctly sent to review | 25 |
| Sent to review although answerable | 160 |
| Mean tool calls per case | 7.74 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 25 | 0 | 0 | 25 | 0 |
| date_shifted | 25 | 0 | 0 | 0 | 25 |
| duplicate | 25 | 0 | 0 | 0 | 25 |
| exact | 25 | 25 | 0 | 0 | 0 |
| fee_net | 25 | 0 | 0 | 0 | 25 |
| fx | 25 | 15 | 0 | 0 | 10 |
| missing_ref | 25 | 0 | 0 | 0 | 25 |
| one_to_many | 25 | 0 | 0 | 0 | 25 |
| unmatched | 25 | 0 | 0 | 0 | 25 |

Audit trails: 225 of 225 hash chains verify, 225 record the scored decision, and in 225 every cited line was returned by a tool.
