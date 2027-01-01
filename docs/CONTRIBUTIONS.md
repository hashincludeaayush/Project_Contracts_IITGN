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

### Aayush Singh (hashincludeaayush)

| Field | Entry |
|---|---|
| Role | Retrieval Owner — responsible for R3 (thin baseline pipeline, chunking, indexing, retrieval) and Decisions 2, 6, 10 (`changed`), and 13; also assisted with Flow/Safety (`src/flow.py`, `src/verify.py`) integration and delivered the final `flow_v4_cohere_rerank_adaptive` (`Cohere-rerank-v4.0-pro` + Adaptive `k`) system (`91.9%` right clause, `100.0%` grounded). |
| Pull requests I wrote | PR #7 (`408b117` — `src/retrieval/` baseline Chroma pipeline, manifest SHA-256 verification with LF normalization, `retrieve_with_audit()`, `src.mask` screening, Decision 2); `retrieval_owner_aayush` updates (BM25 + Chroma Hybrid RRF, local `ContractRouter` `file_filter`, Decisions 6, 10, and 13, `flow_v1`/`flow_v2_partial` integration with `src/flow.py` and `src/verify.py`, `--include-partial`, local `BAAI/bge-reranker-base` (`flow_v3_rerank_adaptive`) and `R8`-logged `AzureCohereReranker` (`Cohere-rerank-v4.0-pro`, `flow_v4_cohere_rerank_adaptive`) with Adaptive `k`). |
| Pull requests I reviewed | PR #1 (`d128cf1`, Malav Modi — initial data profiling/cleaning); PR #3 (`edf6082`, Harshvardhan Raj — `docs/DATA_RULES.md`); PR #4 (`eea03e3`, Harshvardhan Raj — `src/mask.py`); PR #5 (`3b82ae5`, Harshvardhan Raj — `src/verify.py`); PR #8 (`64c3e9c`, Harshvardhan Raj — `src/flow.py`); PR #9 (`3f523f7`, Akhil Maliwal — `golden/golden_set.jsonl`). Reviewed PR #6 (`data_owner_malav`) for GitGuardian secret-scan remediation. |
| Decision records I own, in `docs/decisions/` | `02_chunking.md`, `06_search_method.md`, `10_cutoff_and_k.md`, `13_partial_corpus_policy.md` |
| One decision I took, and the number behind it | Chose wider-pool (`25`) BM25 + Chroma Hybrid RRF with cross-encoder reranking and Adaptive `k` (`min_k=8`, `max_k=12`) plus deterministic `ContractRouter` and `--include-partial` (`Decisions 6, 10, 13`), while keeping `recursive 1500/150` chunking (`Decision 2`): on the 161-question golden set, `Right clause` progressed from `61/99` (`61.6%` in `thin`) → `68/99` (`68.7%` in `thin_hybrid`) → `76/99` (`76.8%` in `thin_hybrid_routed`) → `83/99` (`83.8%` in `thin_hybrid_routed_k8` / `flow_v2_partial`) → `88/99` (`88.9%`, `1/62` = `1.6%` false in local BGE `flow_v3_rerank_adaptive`) → **`91/99` (`91.9%`, `4/62` = `6.5%` false, `96/96` = `100.0%` grounded in `Cohere-rerank-v4.0-pro` `flow_v4_cohere_rerank_adaptive`)**. |
| One thing I got wrong, and what it taught me | Hypothesis that `SemanticChunker` (`min_chunk_size=500`, `percentile=95` + `1500/150` cap) would beat recursive splitting failed: `Right clause` fell (`68/99` → `66/99`) and `wrongly_declined` rose (`20` → `22`) because zero-overlap semantic splits detached section headings and shrank average chunks to `997` chars, so we reverted it. Also had to fix Windows `core.autocrlf` CRLF line endings breaking `clean_sha256` verification in `src/retrieval/index.py`. It taught me to test one change at a time and revert complexity that does not beat the baseline beyond standard error. |
| My chapter in the video | Chapter 3 (Minutes 3–5): Retrieval Owner — showing `thin` (`61/99`, `22.6%` false clause), reading one retrieval failure aloud (`doc_4861.txt` / rank `#9–#21` blindspot), and demonstrating the progression through Hybrid RRF + `ContractRouter` (`flow_v2_partial`: `83.8%`) and final `Cohere-rerank-v4.0-pro` + tuned Adaptive `k` (`flow_v4_cohere_rerank_adaptive`: `91.9%` right clause, `6.5%` false clause, `100.0%` grounded, `3,886` PII-clean calls). [Add timestamps after recording.] |
