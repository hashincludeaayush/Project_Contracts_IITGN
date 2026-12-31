# Decision 1: Which files of the pack never reach the index, and by what rule?

| | |
|---|---|
| Owner | Malav Modi, Data Owner |
| Kind | Settle |
| Belongs to | Requirement R1, link A of the pipeline |
| Status | open — owner to supply actual decision date and sign-off |

> Evidence worksheet, not a final authored decision. Complete the personal account and team attribution before committing; the project requires the decision record to be written and explained by its owner.

## 1. Why it matters to the desk

Indexing a draft, duplicate or incomplete contract can retrieve misleading clauses. Excluding a legitimate agreement solely because it lacks a register reference also reduces coverage.

## 2. Options we considered

| Option | What it would cost |
|---|---|
| Index every text file | Fast, but irrelevant, duplicate, draft or partial evidence may be treated as authoritative. |
| Index only files named in the register | Easy lookup but wrong or missing register references exclude valid evidence (doc_1697.txt). |
| Evidence-first selection with separate partial corpus | More profiling and review, but defensible retrieval policy and lineage. |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| Project brief, pp. 7–11 (C2_W13_Build4_Project_Brief.pdf) | Data families, R1 and Decision 1 | Agreements are contractual quotation sources; corpus must rebuild by script. |
| [Azure Databricks AI Cookbook: Quality data pipeline for RAG](https://learn.microsoft.com/en-us/azure/databricks/agents/tutorials/ai-cookbook/quality-data-pipeline-rag) | User reported reading during planning | Suggested connection: measure document quality and preserve useful structure before chunking. Confirm personal takeaway. |
| [Databricks contract GenAI case study](https://www.databricks.com/blog/cracking-complex-contracts-genai-azure-databricks) | User reported reading this case study | Suggested connection: contract-specific preprocessing and metadata. Confirm personal takeaway. |
| AI chat in ai/[actual saved chat path] | Recursive ingest, hashing, structural profiling, targeted review and remediation | Record AI assistance as required. |

## 4. What we tested ourselves

- py src/profiling.py: 60 files; 44 contract-text candidates; exact duplicate doc_1633/doc_7080; doc_3142/doc_6887 near-duplicate 99.82%; doc_3984 empty; doc_6592 154 words.
- py src/build_corpus.py: 38 primary, 2 partial (doc_4857/doc_5288), 4 excluded or quarantined (doc_1633/doc_3984/doc_6592/doc_6887). Doc_9042 verified removal of 257-byte suffix, 4 indicators before, 0 detected in retained prefix. A prior run verified all published hashes.
- py -m pytest -q src: last reported 45 passed, 1 Windows rename failure. After-fix result: **[actual result]**.
- Evidence: docs/DATA_AUDIT.md, primary/partial corpus manifests, results/security_remediation_audit.json; commit **[verified commit]**. Inventory counts are deterministic, not a sampled rate; no standard error applies.

## 5. What we chose, and why

Implemented choice: use 38 approved primary contracts for the baseline index; retain two partials separately; exclude four other contract candidates and ancillary material. Retain register-referenced exact duplicate doc_7080, exclude draft doc_6887, retain unregistered valid doc_1697 and preserve raw lineage.

**[Owner: confirm and rewrite in your own words.]**

## 6. What we gave up, and what would change our mind

Excluding partials sacrifices some available passages. A recovered complete signed version or independently tested restricted-evidence policy could justify changing selection.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | [Actual contributor] |
| Who argued for another option, and which one? | [Actual discussion, or state none] |
| Who decided? | [Confirm actual decision-maker] |
| Who reviewed this record? | [Named reviewer and PR link] |

## 8. The answer in 60 seconds

[Write yourself: contrast indexing everything, register-only indexing and evidence-first selection. Explain 44 → 38 primary + 2 partial + 4 excluded, canonical filename selection, and what partial-file exclusion costs.]
