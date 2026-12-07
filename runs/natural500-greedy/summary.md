# greedy on natural500

Code version fe4d07c, 500 cases.

| | Value |
|---|---|
| Decided automatically | 500 (coverage 1.0) |
| Correct automatic decisions | 495 (selective accuracy 0.99) |
| Unsafe automatic decisions | 5 (95% upper bound on the error rate 0.0232) |
| Correctly sent to review | 0 |
| Sent to review although answerable | 0 |
| Mean tool calls per case | 7.56 |

| Difficulty | Cases | Correct auto | Unsafe auto | Correct review | Missed |
|---|---|---|---|---|---|
| ambiguous | 2 | 0 | 2 | 0 | 0 |
| date_shifted | 10 | 10 | 0 | 0 | 0 |
| duplicate | 2 | 0 | 2 | 0 | 0 |
| exact | 247 | 247 | 0 | 0 | 0 |
| fee_net | 126 | 126 | 0 | 0 | 0 |
| fx | 107 | 107 | 0 | 0 | 0 |
| missing_ref | 3 | 2 | 1 | 0 | 0 |
| one_to_many | 3 | 3 | 0 | 0 | 0 |

Audit trails: 500 of 500 hash chains verify, 500 record the scored decision, and in 500 every cited line was returned by a tool.
