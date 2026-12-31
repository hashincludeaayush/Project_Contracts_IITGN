# Decision 9: Some register rows are wrong. How far do you trust the register to pick the file for a question?

| | |
|---|---|
| Owner | Malav Modi, Data Owner |
| Kind | Argue |
| Belongs to | Requirement R2, link B of the pipeline |
| Status | open — owner to supply actual decision date and sign-off |

> Evidence worksheet, not a final authored decision. Complete the personal account and team attribution before committing; the project requires the decision record to be written and explained by its owner.

## 1. Why it matters to the desk

A valid filename can point to the wrong agreement. Ignoring the register entirely makes some agreement-ID questions slower or harder to route.

## 2. Options we considered

| Option | What it would cost |
|---|---|
| Treat FILE_REF as definitive | Fast but wrong existing references can yield convincing evidence from the wrong contract. |
| Ignore register and search all agreements | Less dependence on legacy claims but weaker direct lookup and extra search work. |
| Candidate routing with identity and corpus-status validation | More checks and uncertainty handling, while preserving useful ID lookup. |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| Project brief, pp. 7–12 (C2_W13_Build4_Project_Brief.pdf) | Source authority, Decision 9 and costs of false clauses | Agreement text wins; register helps routing but cannot replace legal evidence. |
| AI chat in ai/[actual saved chat path] | Reference inventory and reciprocal file-swap investigation | File existence and agreement identity are distinct checks. Confirm personal takeaway. |

## 4. What we tested ourselves

- py src/build_corpus.py: 42 register rows, 40 distinct normalized filenames, 39 exist. Rows: 39 primary references, 2 partial, 1 missing doc_8983.txt. Primary doc_1697.txt lacks a register row.
- py src/reconcile_register.py and py src/finalize_reconciliation.py: AGR-9075 points to doc_3617.txt but metadata matches doc_9159.txt; AGR-8142 points to doc_9159.txt but metadata matches doc_3617.txt. Two file errors account for six secondary mismatches.
- py -m pytest -q src/test_reconciliation.py: 10 passed, including reciprocal alternative-file matching.
- Evidence: results/reference_validation.csv, results/unregistered_contracts.csv, results/register_check.csv; commit **[actual commit]**. Retrieval accuracy and latency across alternative routing policies have not yet been measured; no standard error claimed.

## 5. What we chose, and why

Recommended routing policy: use the normalized register for candidate lookup, verify corpus status and contractual identity, and corroborate the actual answer against contract text. Missing, conflicting or partial references require a conservative alternate search or decline policy agreed with Retrieval and Safety Owners. This is not proof that the retriever already implements it.

**[Owner: confirm and rewrite in your own words.]**

## 6. What we gave up, and what would change our mind

Identity checks cost latency and may decline answerable questions. Independent golden questions covering wrong references, missing files and unregistered agreements could establish a better policy without increasing wrong-file answers.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | [Actual contributor] |
| Who argued for another option, and which one? | [Actual discussion, or state none] |
| Who decided? | [Confirm actual decision-maker] |
| Who reviewed this record? | [Named reviewer and PR link] |

## 8. The answer in 60 seconds

[Write yourself: contrast direct register routing, full-corpus search and verified candidate routing. Explain the 42 rows/40 distinct references/39 existing files, the two reciprocal swaps and the cost of wrong-file answers. Discuss when to search again or decline.]
