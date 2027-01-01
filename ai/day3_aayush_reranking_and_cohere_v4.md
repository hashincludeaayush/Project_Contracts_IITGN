# Day 3/4 — Aayush Singh: Cross-Encoder Reranking, Adaptive k, and Selecting `flow_v4` (`Cohere-rerank-v4.0-pro`)

1. **Who / Tool / Model / Purpose:** Aayush Singh (Retrieval Owner), Antigravity (Gemini) — diagnose the 13 missed clauses in `flow_v2_partial`, benchmark cross-encoders + Adaptive `k`, update Decision 10 (`changed`), and select `flow_v4_cohere_rerank_adaptive` as the final configuration.

2. **Prompts sent (summary):**
   - Investigated why 13 answerable golden questions remained declined in `flow_v2_partial` despite `ContractRouter` + `k=8`.
   - Asked whether a cross-encoder reranker and Adaptive `k` could recover those clauses, tested local HuggingFace rerankers (`ms-marco-MiniLM-L-6-v2` vs. `BAAI/bge-reranker-base`) and Azure AI Foundry Sweden `Cohere-rerank-v4.0-pro`.
   - Calibrated Adaptive `k` thresholds per reranker and locked `flow_v4_cohere_rerank_adaptive` as final.

3. **Summary of answers:**
   - Diagnostic script revealed all `13` missed clauses sat inside the routed contract (`bm25_rank <= 17`, `chroma_rank <= 21`), with `7` excluded purely because `k_bm25=4, k=8` cut off the candidate pool too early.
   - Tested `cross-encoder/ms-marco-MiniLM-L-6-v2` on the cached 25-chunk pool: degraded top-8 recall (`75/95` vs. `84/95` base RRF), so rejected it.
   - Tested `BAAI/bge-reranker-base` (FP32, after timing FP16 ~2.5x slower on GTX 1650): reached `92/95` (`96.8%`) primary recall at `k=12`, lifting end-to-end `flow_v3_rerank_adaptive` (`min_k=8`, `max_k=12`, `0.01/0.01`) to `88/99` (`88.9%`) right clause, `1/62` (`1.6%`) false clause, `91/91` (`100.0%`) grounded.
   - Added `R8`-logged `AzureCohereReranker` (`src/retrieval/llm_client.py`) pointing to `AZURE_FOUNDRY_SWEDEN_BASE_URL` / `AZURE_FOUNDRY_SWEDEN_API_KEY` (`Cohere-rerank-v4.0-pro`, handling Azure's `20,000 TPM / 20 RPM` limit via `retry-after-ms` backoff). Placed golden evidence in top-5 (`6/9` at rank `#1`) on all 9 remaining misses, recovering `3/9` end-to-end (`G050`, `G116`, `G151`).
   - Tuned Adaptive `k` (`--adaptive-min-score 0.50 --adaptive-rel-ratio 0.65`) for Cohere's `[0.37..0.97]` scale and ran all 161 golden questions (`flow_v4_cohere_rerank_adaptive`), reaching `91/99` (`91.9%`) right clause, `4/62` (`6.5%`) false clause, and `96/96` (`100.0%`) grounded citations.

4. **What we used, what we rejected, and why:**
   - **Chosen Final (`flow_v4_cohere_rerank_adaptive`):** Pool `25` Hybrid RRF -> `Cohere-rerank-v4.0-pro` -> Adaptive `k` (`min_k=8`, `max_k=12`, `min_score=0.50`, `rel_ratio=0.65`) inside `src/flow.py` (`--include-partial`). Chosen for highest `Right clause` recall (`91.9%`), `1` `wrong_clause`, native `32k` context, and Hinglish robustness.
   - **Kept as Fallback (`flow_v3_rerank_adaptive`):** `BAAI/bge-reranker-base` (`88.9%` right, `1.6%` false) stays selectable locally if Azure Sweden quota is unavailable.
   - **Rejected:** `cross-encoder/ms-marco-MiniLM-L-6-v2` (hurt top-8 recall) and FP16 on GTX 1650 (slower than FP32).

5. **What we verified, and how:**
   - `python -m pytest src/test_verify.py src/test_flow.py src/test_retrieval_rerank.py`: `31 passed in 3.84s` (including `test_cohere_reranker_retries_429_and_logs_without_secrets`).
   - `python client/accept.py score --key golden/golden_set.jsonl --pred results/golden/flow_v4_cohere_rerank_adaptive.jsonl --out results/golden/flow_v4_cohere_rerank_adaptive.json`: `96/96` (`100.0%`) grounded, `91/99` (`91.9%` ± `2.7`) right clause, `4/62` (`6.5%` ± `3.1`) false clause, `all_terms_pass: true`.
   - `python client/accept.py check --pred results/golden/flow_v4_cohere_rerank_adaptive.jsonl`: `0` quotes not in cited file.
   - `python client/accept.py pii --log logs/llm_calls.jsonl`: `Scanned 3886 logged calls`, `0` PII hits (`PASS`).
