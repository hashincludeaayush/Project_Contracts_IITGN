TEMPLATE: delete this line when you fill this file.

# Evaluation log

Owner: <Evaluation Owner>. One row per run on the golden set, written on the day of the run.

Rules:

1. Row 1 is the thin pipeline, before any improvement. It is your baseline.
2. Every later row changes one thing against the row it names in "Compared with". Two changes in one row cannot be credited to either.
3. Every number names the file `client/accept.py score --out` wrote it to, and carries its standard error.
4. "Keep" or "revert" is a decision. Say in one line whether the move is larger than the noise of your golden set.

| # | Day | System name | The one change | Compared with | Right clause (of n) ± SE | False clause (of n) ± SE | Quotes found | Tokens per question | Result file | Keep or revert, and why | Commit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | | thin | none: the baseline | | | | | | | | |
| 2 | | | | 1 | | | | | | | |

## The golden set these numbers come from

- Questions: <n>, of which <n> must be declined. Agreements covered: <n>.
- Labellers' raw agreement and Cohen's kappa, from `client/accept.py agree`: <values>.
- Disagreements and how each was settled: <list, by qid>.

## Why the previous vendor's 94 percent cannot be compared with our numbers

<Read `reports/pilot_summary_previous_vendor.md` in the hand-over. Give at least three reasons, each tied to a row of the vendor's own table, and say what one standard error on the vendor's test would be if the test were sound.>

## Frozen-test runs

| System | Commit | Right clause (of 60) | False clause (of 40) | Quotes found | Terms passed |
|---|---|---|---|---|---|
| | | | | | |
