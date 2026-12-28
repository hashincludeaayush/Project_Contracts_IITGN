# Results

Every number you report comes from a file in this folder. Never edit these files by hand; your git history shows every change.

| Path | Written by | What it holds |
|---|---|---|
| `golden/<system>.jsonl` | your code | Answers to your golden set |
| `golden/<system>.json` | `accept.py score --out` | The client's terms for that system on your golden set |
| `register_check.csv` | your code | Register rows that contradict the agreement: `agreement_id,field,register_value,contract_value,evidence`, where `field` is `date`, `law`, `party` or `file` |
| `final/<system>.jsonl` | your code | Answers to the client's frozen test |
| `final/<system>.json` | `accept.py test` | The official frozen-test result, with the commit hash |
| `test_runs.log` | `accept.py test` | Every frozen-test run ever made in this repository, with time, commit and result |

Use one short name per system and keep it everywhere: `thin` for the baseline, then names that say the one change, such as `thin_hybrid` or `flow_v1`.

`test_runs.log` is appended, never rewritten. A log that shows many runs, or runs before the freeze day, tells a reader that the test was used for tuning.
