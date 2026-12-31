# Decision 5: What tells a real contradiction in the register from one fact written two ways?

| | |
|---|---|
| Owner | Malav Modi, Data Owner |
| Kind | Measure |
| Belongs to | Requirement R2; informs link B routing |
| Status | open — owner to supply actual decision date and sign-off |

> Evidence worksheet, not a final authored decision. Complete the personal account and team attribution before committing; the project requires the decision record to be written and explained by its owner.

## 1. Why it matters to the desk

False contradictions create unnecessary manual work; missed contradictions can lead to the wrong agreement. Formatting differences must be distinguished from genuinely different contractual identities or dates.

## 2. Options we considered

| Option | What it would cost |
|---|---|
| Raw string equality | Fast, but punctuation, aliases, date formats and reversed party order can become false alarms. |
| Normalized comparison alone | Useful baseline but cannot reliably resolve legal identity, amendment dates or swapped references. |
| Normalized comparison with evidence review and root-cause checks | More review effort, but supports traceable findings and preserves unresolved cases. |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| Project brief, pp. 7, 10–12 (C2_W13_Build4_Project_Brief.pdf) | R2, Decision 5 and scorer terms | Compare four fields; agreement evidence wins; report detection and false alarms. |
| AI chat in ai/[actual saved chat path] | CSV parsing, normalization, independent extraction and reconciliation | Record AI assistance and confirm personal takeaway. |

## 4. What we tested ourselves

- py src/register_cleaner.py: 42 rows preserved; 4 missing normalized dates, 3 missing governing-law claims, 1 missing extension corrected.
- py src/metadata_review.py finalize: 40 documents, 160 fields reviewed (99 verified, 25 corrected, 36 insufficient); 149/149 evidence excerpts located (146 exact, 3 whitespace-normalized).
- py src/reconcile_register.py: 168 comparisons; 133 matches, 17 contradiction candidates, 1 missing file, 4 party-review cases, 7 missing register values and 6 insufficient.
- py src/finalize_reconciliation.py: 135 matches, 13 contradictions (3 file, 4 law, 4 date, 2 party), 6 secondary swap mismatches, 1 amendment-date review, 7 missing, 6 insufficient. Four party alias cases resolved.
- py -m pytest -q src/test_reconciliation.py: 10 passed, including reciprocal swap evidence and row preservation.
- Evidence: results/reconciliation_audit.csv, reconciliation_reviewed.csv, register_check.csv; commit **[actual commit]**. Full-register counts, not sampled estimates. No raw-string baseline, independent golden-set comparison or official false-alarm score measured; do not invent them.

## 5. What we chose, and why

Implemented choice: normalize comparison representations while retaining source claims, extract contract metadata independently and review ambiguous dates, aliases and root causes. Treat the six field mismatches from two swapped files as secondary consequences. Thirteen reviewed findings are not the official 14-case score.

**[Owner: confirm and rewrite in your own words.]**

## 6. What we gave up, and what would change our mind

Human review adds effort. Similarity is not legal identity proof and unresolved facts are not forced into the report. New evidence or a held-out comparison showing unacceptable misses or false alarms would justify revising the rules.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | [Actual contributor] |
| Who argued for another option, and which one? | [Actual discussion, or state none] |
| Who decided? | [Confirm actual decision-maker] |
| Who reviewed this record? | [Named reviewer and PR link] |

## 8. The answer in 60 seconds

[Write yourself: explain the difference between raw comparison and evidence-backed review, the 168 comparisons, alias and amendment cases, reciprocal swaps and why 13 findings are not an official score. Identify which comparison is still missing.]
