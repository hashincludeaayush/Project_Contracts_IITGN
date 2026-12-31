TEMPLATE: delete this line when you fill this file.

# Who did what

Marks are individual. Each member's marks rest on that member's own commits, reviews, answers and chapter in the video. This file is the map that points to that evidence; the evidence itself is the git history.

## Rules every member follows

1. Commit under your own GitHub account, with the name and email of that account.
2. Every change lands through a pull request reviewed by a named teammate. Nobody merges their own pull request.
3. Work done in a pair carries a `Co-authored-by:` line in the commit message for the second person.
4. Every member has a chapter in the video and explains their own part in it.
5. Any member may be asked about any part of the project, so read every pull request your team merges and every decision record in `docs/decisions/`.

## Roles

| Role | Owns in code | Requirements | Decisions in `docs/DECISIONS.md` |
|---|---|---|---|
| Data Owner | Ingest, the data audit, the register check | R1, R2 | 1, 5 and 9: which files and register rows can be trusted |
| Retrieval Owner | Chunking, the index, retrieval, the thin pipeline | R3 | 2, 6 and 10: what the retriever returns, and how much of it |
| Evaluation Owner | The golden set, the evaluation log, the frozen-test runs | R4, R5 | 3, 7 and 11: whether a change is real or noise |
| Flow and Safety Owner | The LangGraph flow, the citation check, masking and the call log | R6, R7, R8 | 4, 8 and 12: when the assistant declines, and what may leave your code |

Team of three: the Retrieval Owner also takes R6, and the third member takes R7 and R8 with the evaluation work. A decision goes with its requirement.

## Members

Copy one block per member. Each member fills and commits their own block.

### Malav Modi (MalavIITGN)

| Field | Entry |
|---|---|
| Role | Data Owner — responsible for R1 (clean corpus and data audit) and R2 (register reconciliation). Implemented recursive ingestion, data profiling, document classification, duplicate detection, contract filtering, three-stage text cleaning, security remediation, register normalization, reference validation, metadata extraction, evidence verification and register reconciliation. |
| Pull requests I wrote | [Add actual PR links] — Recursive ingestion and profiling; contract filtering and cleaning pipeline; register normalization and reference validation; metadata extraction and verification; register reconciliation and regression testing; data audit and decision documentation. |
| Pull requests I reviewed | [Add actual PR links and teammate names after completing reviews.] |
| Decision records I own, in `docs/decisions/` | `01_document_selection.md`, `05_register_reconciliation.md`, `09_register_trust.md` |
| One decision I took, and the number behind it | I decided to use evidence-based document selection instead of indexing every contract file or relying exclusively on the register. Of 44 contract-text candidates, 38 were approved for primary retrieval, 2 were preserved separately as partial evidence, and 4 were excluded or quarantined. This prevented duplicate agreements, drafts, empty documents and non-contract content from entering the primary index. |
| One thing I got wrong, and what it taught me | Initially, my date extraction rules captured dates belonging to previously referenced agreements alongside the current agreement date. For example, `doc_6744.txt` contained both the actual agreement date, November 25, 2019, and an unrelated Studio Lease date, February 23, 1996. This taught me that extraction coverage does not guarantee semantic accuracy. I introduced contextual extraction, targeted metadata review and evidence validation, ultimately validating all 149 retained evidence excerpts across 40 documents. |
| My chapter in the video | Data preparation, quality assurance and register reconciliation — demonstrating recursive ingestion of 60 files, selection of 38 primary and 2 partial contracts, three-stage cleaning, security remediation, preservation of all 42 register records, metadata verification and identification of 13 evidence-backed register contradictions across 168 comparisons. [Add actual video timestamps after recording.] |