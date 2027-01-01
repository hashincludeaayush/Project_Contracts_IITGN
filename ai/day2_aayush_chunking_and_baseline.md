# Day 2 — Aayush Singh: Baseline Chunking, Manifest Verification, and Thin Pipeline

1. **Who / Tool / Model / Purpose:** Aayush Singh (Retrieval Owner), Antigravity (Gemini Hydrogen High) — design the `R3` Chroma-only thin baseline, align `index.py` / `retrieve.py` with the Data Owner's `corpus_manifest.json` and Flow/Safety's `retrieve_with_audit()` interface, and record Decision 2 (`docs/decisions/02_chunking.md`).

2. **Prompts sent (summary):**
   - Asked how to translate the baseline retrieval setup into `src/retrieval/index.py`, `src/retrieval/retrieve.py`, `src/retrieval/run.py`, and `src/retrieval/llm_client.py` with `src/llm_log.py` call logging (`R8`).
   - Asked how to align with the Data Owner's handover (`corpus_manifest.json`, 38 primary vs. 2 partial contracts, SHA-256 verification) and expose `retrieve_with_audit()` + source eligibility to the Flow and Safety Owner.
   - Reported `ValueError: SHA-256 mismatch for doc_1035.txt` when running `python -m src.retrieval.index --rebuild` on Windows.

3. **Summary of answers:**
   - Implemented `LoggedEmbeddings` and `logged_chat()` wrapping every embedding and chat call through `src/llm_log.py`, and set up `RecursiveCharacterTextSplitter(chunk_size=1500, chunk_overlap=150, add_start_index=True)` with `hnsw:space="cosine"` in Chroma.
   - Added `corpus_manifest.json` verification, `include_partial=False` eligibility enforcement, and standardized `Passage` + `RetrievalResult` dicts in `retrieve_with_audit()`.
   - Diagnosed the Windows `doc_1035.txt` SHA-256 mismatch as Git `core.autocrlf` converting LF (`\n`) to CRLF (`\r\n`) on checkout while `build_corpus.py` hashed LF bytes; updated `load_manifest_documents()` to normalize `\r\n -> \n` and check both raw and LF hashes.

4. **What we used, what we rejected, and why:**
   - **Used:** `RecursiveCharacterTextSplitter(1500, 150)` with paragraph/sentence separators (`\n\n`, `\n`, `. `) and `Chroma` similarity search (`k=4`) for the Day 2 `thin` baseline, plus `src.mask` integration in `mask_query()`.
   - **Rejected (deferred to Day 3):** Hybrid BM25, MMR, and semantic chunking were excluded from `thin` so Row 1 in `docs/EVAL_LOG.md` would be an unoptimized baseline (`R3`/`R5`).

5. **What we verified, and how:**
   - Verified LF-normalized SHA-256 across all `38` primary contracts in `data/clean/contracts/corpus_manifest.json` (`38 checked, 0 mismatches`).
   - Ran `python -m src.retrieval.index --rebuild` and smoke-tested `client/sample_questions.jsonl` (`accept.py check`: `S03` quoted `doc_2200.txt` verbatim; `accept.py pii`: `20` calls, `0` PII hits), then ran `thin` on `golden/golden_set.jsonl` (`results/golden/thin.json`: `61/99` right clause = `61.6%`, `14/62` false clause = `22.6%`, `81/89` grounded = `91.0%`; `accept.py pii`: `342` calls, `0` hits).
