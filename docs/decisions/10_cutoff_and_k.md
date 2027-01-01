# Decision 10: How many passages reach the model, in what order, and what score is too weak to send?

| | |
|---|---|
| Owner | Aayush Singh, Retrieval Owner |
| Kind | Argue |
| Belongs to | Requirement R3 / R5, link C of the pipeline |
| Status | changed on 2027-01-01 |

## 1. Why it matters to the desk

Sending too few passages (`k`) misses valid clauses inside long contracts (`wrongly declined`), forcing desk analysts to read the full PDF themselves. Sending too many passages—or passing low-relevance hits from unrelated agreements—wastes tokens and increases `false clause` risk, which destroys Legal Counsel's trust.

## 2. Options we considered

| Option | What it would cost |
|---|---|
| `k=5` hybrid RRF (`k_bm25=4`, `score_threshold=None`) with `file_filter` | Lower prompt tokens and `6.5%` false clauses (`4/62`), but missed `15` primary-contract clauses (`76.8%` right clause). |
| `k=8` hybrid RRF (`k_bm25=4`, `score_threshold=None`) with `file_filter` | ~60% more context tokens per question, but lifted right clauses to `83.8%` (`83/99`) while keeping false clauses at `8.1%` (`5/62`). |
| Add a hard normalized-RRF `score_threshold` cutoff | Rank-based RRF assigns `1.0` to any #1 hit regardless of true cosine similarity; a naive RRF cutoff either filters nothing or drops valid single-hit matches. |
| Wide-pool Hybrid RRF (`rerank_pool=25`) -> `BAAI/bge-reranker-base` CrossEncoder + Adaptive `k` (`min_k=8`, `max_k=12`, `min_score=0.01`, `rel_ratio=0.01`) inside `R6`/`R7` flow | Adds local GPU/CPU cross-encoder inference (~1-2s/query), recovers buried clauses (`G017, G046, G083, G102, G106, G107`), lifting `Right clause` to **`88.9%` (`88/99`)** and cutting `False clause` to **`1.6%` (`1/62`)** in `flow_v3_rerank_adaptive`. |
| Wide-pool Hybrid RRF (`rerank_pool=25`) -> `Cohere-rerank-v4.0-pro` (Azure AI Foundry Sweden, `logged_call`) + tuned Adaptive `k` (`min_k=8`, `max_k=12`, `min_score=0.50`, `rel_ratio=0.65`) | Subject to Azure `20,000 TPM / 20 RPM` quota (`~7m 26s` across 161 queries with `429` backoff) and external `R8` payload logging; lifts `Right clause` further to **`91.9%` (`91/99`)**, cuts `wrong_clause` to `1` and `wrongly_declined` to `7`, with **`4/62` (`6.5%`)** `False clause` (`all_terms_pass: true`). |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| Project brief, pp. 9–12 (`C2_W13_Build4_Project_Brief.pdf`) | Link C, Decision 10, and client acceptance terms | Balance `wrongly declined` (analyst time) against `false clause` (`≤ 15%`, counsel trust); keep error bars beside every rate. |
| `src/retrieval/retrieve.py` & `src/retrieval/router.py` | Hybrid RRF ranking (`weights=[0.5, 0.5]`, `rrf_k=60`) and eligibility gating | Once `file_filter` locks onto a candidate contract, `k` controls within-contract recall while `_check_eligibility` blocks missing/excluded files before model calls. |

## 4. What we tested ourselves

- **`thin_hybrid_routed` (`k=5, k_bm25=4`, `route-files`)** on `golden/golden_set.jsonl` (`161` questions): `76/99` right clause (`76.8%` ± `4.2`), `4` wrong clause, `19` wrongly declined (`4` partial, `15` missed inside primary contracts), `4/62` false clause (`6.5%` ± `3.1`), `80/84` grounded (`95.2%` ± `2.3`) — `results/golden/thin_hybrid_routed.json` (commit `4f3bb3a`).
- **`thin_hybrid_routed_k8` (`k=8, k_bm25=4`, `route-files`)** on the same `161` questions: `83/99` right clause (`83.8%` ± `3.7`), `6` wrong clause, `10` wrongly declined (`4` partial, only `6` missed across all 38 primary contracts), `5/62` false clause (`8.1%` ± `3.5`), `89/94` grounded (`94.7%` ± `2.3`) — `results/golden/thin_hybrid_routed_k8.json`.
- Inspecting the `5` false clauses (`G008`, `G041`, `G061`, `G089`, `G153`) showed all `5` were routed to the right contract and retrieved genuinely relevant sections (e.g., *Term & Termination*), where the LLM still wrote `"No"` inside `answer` yet returned `route="answer"`—a `flow.py` / `verify.py` abstention problem (`R6`/`R7`), not a weak-retrieval-score problem.
- `python client/accept.py pii --log logs/llm_calls.jsonl` passed on `1,645` logged calls (`0` PII hits).
- **Updated (`flow_v3_rerank_adaptive` — wider pool `25` + `BAAI/bge-reranker-base` + Adaptive `k` `8..12`)**: Post-evaluation error analysis on `flow_v2_partial` showed `k_bm25=4, k=8` excluded evidence at BM25 rank `5–17` and Chroma rank `10–21`. Testing rerankers on the cached candidate pool showed `cross-encoder/ms-marco-MiniLM-L-6-v2` degraded top-8 recall (`75/95` vs `84/95` RRF), whereas `BAAI/bge-reranker-base` reached **`92/95` (`96.8%`)** primary recall by `k=12`. Full end-to-end evaluation (`results/golden/flow_v3_rerank_adaptive.json`) moved metrics across all 161 golden questions:
  - `Right clause`: `83/99` (`83.8%`) → **`88/99` (`88.9%` ± `3.2`)** (`+5` clauses; `wrongly_declined`: `13 → 9`)
  - `False clause`: `2/62` (`3.2%`) → **`1/62` (`1.6%` ± `1.6`)**
  - `Grounded quotes`: `88/88` (`100.0%`) → **`91/91` (`100.0%`)**, `0` unverified quotes (`accept.py check`)
  - `PII check`: `3,351` logged calls scanned → `0` PII found (`PASS`)
- **Cloud Reranker Benchmark (`flow_v4_cohere_rerank_adaptive` — `Cohere-rerank-v4.0-pro` on Azure Sweden + tuned Adaptive `k` `min_score=0.50`, `rel_ratio=0.65`)**: Reranking the same `25`-chunk pool with `Cohere-rerank-v4.0-pro` (`32k` context, multilingual) placed golden evidence in top-5 (`6/9` at rank 1) on all `9` clauses missed by `flow_v3`. Because Cohere assigns `0.37–0.77` scores to tail chunks, tuning Adaptive `k` (`min_score=0.50, rel_ratio=0.65`) and running all `161` golden questions (`7m 26s`, with `logged_call` + `429` retry) reached (`results/golden/flow_v4_cohere_rerank_adaptive.json`):
  - `Right clause`: **`91/99` (`91.9%` ± `2.7`)** (`wrong_clause`: `1`, `wrongly_declined`: `7`)
  - `False clause`: **`4/62` (`6.5%` ± `3.1`)** (passes `≤ 15%`)
  - `Grounded quotes`: **`96/96` (`100.0%`)**, `0` unverified quotes (`accept.py check`), `3,886` logged calls PII-clean (`PASS`)

## 5. What we chose, and why

We chose **`flow_v4_cohere_rerank_adaptive`** as our final retrieval and answer-flow configuration: **wider-pool Hybrid RRF (`rerank_pool=25`) reranked by `Cohere-rerank-v4.0-pro` (Azure AI Foundry Sweden, `logged_call` + `429` retry) with tuned Adaptive `k` (`min_k=8`, `max_k=12`, `adaptive_min_score=0.50`, `adaptive_rel_ratio=0.65`) inside `src/flow.py` (`--include-partial`)**. It delivers the highest recall across the `161`-question golden set — **`91/99` (`91.9%` ± `2.7`) `Right clause`**, only **`1` `wrong_clause`**, **`7` `wrongly_declined`**, **`96/96` (`100.0%`) grounded citations**, and **`4/62` (`6.5%` ± `3.1`) `False clause`** (`all_terms_pass: true`). Local `BAAI/bge-reranker-base` (`flow_v3_rerank_adaptive`: `88/99` right, `1/62` false) remains supported via `--reranker-model BAAI/bge-reranker-base` as an offline fallback, and `--mode thin` (`include_partial=False`) stays untouched for baseline verification.

## 6. What we gave up, and what would change our mind

- **What changed our original decision (`k=8`, `k_bm25=4` → `flow_v3` → `flow_v4`):** Error analysis on `flow_v2_partial` showed `k_bm25=4, k=8` silently dropped relevant clauses ranked `#9–#21`, leaving `13` wrongly declined questions; expanding the pool to `25` and using `BAAI/bge-reranker-base` reached `88/99` (`88.9%`), and upgrading to `Cohere-rerank-v4.0-pro` (32k window, Hinglish/multilingual handling, tuned `0.50/0.65` Adaptive `k`) recovered `3` additional clauses end-to-end (`91/99` = `91.9%`, placing all `9` previously missed queries in top-5).
- **What we give up:** Relying on `Cohere-rerank-v4.0-pro` subjects batch runs to Azure Sweden's `20,000 TPM / 20 RPM` rate limit (`~7m 26s` across 161 queries via `429` retry backoff) and increases `False clause` from `1/62` (`1.6%` local BGE) to `4/62` (`6.5%`, still well under the `15%` cap). If Azure Sweden quota is unavailable during `v1-freeze`, passing `--reranker-model BAAI/bge-reranker-base --adaptive-min-score 0.01 --adaptive-rel-ratio 0.01` switches immediately to the local `88.9%` profile.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | Aayush Singh |
| Who argued for another option, and which one? | Aayush Singh (tested `k=5` and keeping `k_bm25=4` fixed before expanding `k` to `8`) |
| Who decided? | Aayush Singh |
| Who reviewed this record? | Pending PR review on `retrieval_owner_aayush` |

## 8. The answer in 60 seconds

Once `ContractRouter` narrows retrieval to the candidate contract, our earlier `k=8` Hybrid RRF (`k_bm25=4`) dropped evidence ranked `#9–#21`, leaving `13` missed clauses in `flow_v2_partial`. We updated Decision 10 to fetch a `25`-chunk BM25 + Chroma RRF pool and chose **`Cohere-rerank-v4.0-pro` with tuned Adaptive `k` (`min_k=8`, `max_k=12`, `min_score=0.50`, `rel_ratio=0.65`)** as our final configuration (`flow_v4_cohere_rerank_adaptive`), lifting `Right clause` from **`83.8%` (`83/99`) to `91.9%` (`91/99`)** with **`100.0%` (`96/96`) grounded citations**, **`1` `wrong_clause`**, and **`6.5%` (`4/62`) `False clause`** (keeping local `BAAI/bge-reranker-base` at `88.9%` / `1.6%` false as an offline fallback).
