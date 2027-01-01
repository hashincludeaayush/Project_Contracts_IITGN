# Day 3 — Aayush Singh: Hybrid RRF Search (Decision 6) and Semantic Chunking Revert

1. **Who / Tool / Model / Purpose:** Aayush Singh (Retrieval Owner), Antigravity (Gemini Hydrogen High) — test BM25 + Chroma Hybrid RRF (`k=5`) and evaluate whether `SemanticChunker` improves over `recursive 1500/150` under `R5` single-variable testing.

2. **Prompts sent (summary):**
   - Requested implementing BM25 + Chroma Hybrid RRF (`k=5`, `k_bm25=4`, weights `[0.5, 0.5]`) matching `rag.ipynb`, and asked whether MMR should be used.
   - Asked for a review and test of `SemanticChunker(min_chunk_size=500, percentile=95)` + `RecursiveCharacterTextSplitter(1500, 150)` with Chroma `similarity` (no MMR) from `rag_-_sem.ipynb`.
   - Asked why `thin_hybrid_sem` did not beat `thin_hybrid` even though grounding rose from `89.4%` to `93.5%`.

3. **Summary of answers:**
   - Implemented `BM25Okapi` (`k_bm25=4`) + Chroma `similarity` (`k=5`) with weighted RRF (`[0.5, 0.5]`, `rrf_k=60`) in `src/retrieval/retrieve.py`, reusing existing Chroma chunks (`vectorstore.get`) and enforcing `include_partial` and `file_filter` on BM25 hits as well.
   - Advised against MMR on unrouted global search across 38 contracts because diversity penalization pulls chunks from unrelated contracts.
   - Added `--chunker semantic` (`min_chunk_size=500`, `percentile=95` + `1500/150` cap) to `src/retrieval/index.py` and compared `data/index_sem/chunks.jsonl` (`873` chunks, avg `997` chars, `min=1`) and question diffs (`G018`, `G027`, `G035`) against `thin_hybrid`.

4. **What we used, what we rejected, and why:**
   - **Kept (`Decision 6`):** `thin_hybrid` (`BM25 k=4 + Chroma similarity k=5`, RRF `[0.5, 0.5]`) — `Right clause` moved from `61/99` (`61.6%`) to `68/99` (`68.7%` ± `4.7` pts, `+7.1` pts > `1` SE).
   - **Rejected / Reverted:** `thin_hybrid_sem` (`SemanticChunker 500/95`) — `Right clause` dropped to `66/99` (`66.7%`, `wrongly_declined` rose `20 -> 22`) because zero-overlap semantic splits detached section headings (`G018`, `G027`, `G035`) while adding sentence-embedding cost; the `93.5%` grounding gain was still `< 98%` and superseded by `R7` verification.

5. **What we verified, and how:**
   - Scored `results/golden/thin_hybrid.jsonl` (`68/99` right, `15/62` false, `84/94` grounded; `accept.py pii`: `664` calls, `0` hits) and `results/golden/thin_hybrid_sem.jsonl` (`66/99` right, `15/62` false, `86/92` grounded; `accept.py pii`: `1,033` calls, `0` hits).
   - Recorded Decision 6 in `docs/decisions/06_search_method.md`.
