# Day 3 — Aayush Singh: Candidate-File Routing, Top-k=8 (Decision 10), and LangGraph Flow Integration

1. **Who / Tool / Model / Purpose:** Aayush Singh (Retrieval Owner), Antigravity (Gemini Hydrogen High) — design local `file_filter` routing (`ContractRouter`), tune `k` (`5 -> 8`) for Decision 10, and integrate `ContractRetriever` + `ContractRouter` with `src/flow.py` and `src/verify.py`.

2. **Prompts sent (summary):**
   - Asked how to implement `file_filter` using the Data Owner's cleaned artifacts without leaking register PII or failing on swapped/missing/unregistered files.
   - Asked whether adaptive `k` or a cross-encoder reranker helps, and requested single-variable testing of `--k 8` (holding `k_bm25=4` fixed).
   - Integrated `src/flow.py` + `src/verify.py` (`flow_v1`) and investigated why the initial `flow_v1` score dropped from `83/99` to `58/99` (`28` lost answers), then patched `src/verify.py` and re-ran.

3. **Summary of answers:**
   - Built `src/retrieval/router.py` (`ContractRouter`) using `reviewed_contract_metadata.json` (verified party names), `normalized_register.csv`, and `reconciliation_reviewed.csv` overrides (`AGR-9075`/`AGR-8142`), omitting `OWNER`/`OWNER_EMAIL`/`OWNER_PHONE` and relying strictly on reviewed contract metadata for party matching (avoiding wrong register party entries like `AGR-4789`).
   - Verified `k=8` (`k_bm25=4`) inside routed contracts gained `+7` right clauses (`76/99 -> 83/99`), and diagnosed the initial `flow_v1` `58/99` drop as two bugs in `src/verify.py`: (1) nested `scan_batch_2019.zip` members (`13` lost answers across `doc_3244.txt`, `doc_3939.txt`, `doc_4468.txt`, `doc_5150.txt`, `doc_7003.txt`), and (2) raw-archive contiguous matching rejecting Data-Owner-cleaned passages (`15` lost answers where `clean_exact=True` and `raw_exact=False` due to stripped page headers/line wraps).
   - Updated `src/verify.py` with nested `.zip` traversal and clean-exact + `≥ 80%` raw 5-gram verification, and added `router`, `k=8`, and retry failure feedback into `src/flow.py`.

4. **What we used, what we rejected, and why:**
   - **Used:** `ContractRouter` (`file_filter`), `k=8` (`k_bm25=4`), `score_threshold=None` (since RRF scores are rank-only and all 5 false clauses in `k8` were genuine sections requiring `flow.py` / `verify.py` abstention), and nested-zip + clean-contiguous + 80% raw 5-gram verification in `src/verify.py`.
   - **Rejected (deferred):** Heavy `sentence-transformers` cross-encoder reranker (unnecessary latency/footprint on a 2-core Codespace once `file_filter` + `k=8` narrowed search to 1 contract).

5. **What we verified, and how:**
   - `thin_hybrid_routed` (`k=5`): `76/99` (`76.8%`), `4/62` false (`6.5%`), `80/84` grounded (`95.2%`); `accept.py pii`: `1,339` calls, `0` hits.
   - `thin_hybrid_routed_k8` (`k=8`): `83/99` (`83.8%`), `5/62` false (`8.1%`), `89/94` grounded (`94.7%`); `accept.py pii`: `1,645` calls, `0` hits. Recorded Decision 10 (`docs/decisions/10_cutoff_and_k.md`).
   - `pytest src/test_verify.py src/test_flow.py` and `flow_v1`: `82/82` grounded (`100.0%`, `PASS`), `78/99` right clause (`78.8%` ± `4.1`, `PASS`), `0/62` false clause (`0.0%`, `PASS`); `accept.py check`: `0` missing quotes; `accept.py pii`: `2,303` calls, `0` hits (`PASS`).
   - `flow_v2_partial` (`--include-partial` on `data/index_partial`, Decision 13 `docs/decisions/13_partial_corpus_policy.md`): `88/88` grounded (`100.0%`, `PASS`), `83/99` right clause (`83.8%`, `PASS`), `2/62` false clause (`3.2%`, `PASS`), `all_terms_pass: true`.
