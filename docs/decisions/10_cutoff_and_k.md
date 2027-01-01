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
| Wide-pool Hybrid RRF (`rerank_pool=25`) -> `BAAI/bge-reranker-base` CrossEncoder + Adaptive `k` (`min_k=8`, `max_k=12`, `min_score=0.01`, `rel_ratio=0.01`) inside `R6`/`R7` flow | Adds local GPU/CPU cross-encoder inference (~1-2s/query), but recovers buried clauses (`G017, G046, G083, G102, G106, G107`) that missed fixed `k_bm25=4, k=8` RRF, lifting `Right clause` to **`88.9%` (`88/99`)** and cutting `False clause` to **`1.6%` (`1/62`)** in `flow_v3_rerank_adaptive`. |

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

## 5. What we chose, and why

We upgraded our recommended flow configuration from fixed `k=8` Hybrid RRF (`k_bm25=4`) to **wider-pool Hybrid RRF (`rerank_pool=25`) reranked by `BAAI/bge-reranker-base` with Adaptive `k` (`min_k=8`, `max_k=12`, `adaptive_min_score=0.01`, `adaptive_rel_ratio=0.01`)**. Keeping `--rerank` and `--adaptive-k` explicit flags preserves baseline reproducibility (`thin` / `flow_v2_partial`), while enabling them inside `src/flow.py` raises `Right clause` by `+5.1` percentage points (`> 1.5 SE`) to `88.9%` and halves `False clause` to `1.6%`. Missing/ineligible files (`doc_8983.txt`) remain rejected deterministically before any LLM call, and ungrounded/abstention errors remain guarded by `src/verify.py` (`R7`) and `src/flow.py` (`R6`).

## 6. What we gave up, and what would change our mind

- **What changed our original decision (`k=8`, `k_bm25=4`):** Error analysis on `flow_v2_partial` showed `k_bm25=4, k=8` silently dropped relevant clauses ranked `#9–#21`, leaving `13` wrongly declined questions; expanding the pool to `25`, reranking with `BAAI/bge-reranker-base` (FP32, as FP16 was ~2.5x slower on GTX 1650), and allowing Adaptive `k` up to `12` recovered `5` net clauses (`83 -> 88`) and cut false clauses (`2 -> 1`).
- **What we give up:** Running the cross-encoder adds `~1–2s` local inference per query (requiring `sentence-transformers`), and Adaptive `k` (`avg ~9.5` chunks vs fixed `8`) uses slightly more prompt tokens. If CPU-only latency becomes limiting, disabling `--rerank` cleanly falls back to `flow_v2_partial` (`83.8%`).

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | Aayush Singh |
| Who argued for another option, and which one? | Aayush Singh (tested `k=5` and keeping `k_bm25=4` fixed before expanding `k` to `8`) |
| Who decided? | Aayush Singh |
| Who reviewed this record? | Pending PR review on `retrieval_owner_aayush` |

## 8. The answer in 60 seconds

Once `ContractRouter` narrows retrieval to the candidate contract, our earlier `k=8` Hybrid RRF (`k_bm25=4`) dropped evidence ranked `#9–#21`, leaving `13` missed clauses in `flow_v2_partial`. We updated Decision 10 to fetch a `25`-chunk BM25 + Chroma RRF pool, rerank locally with `BAAI/bge-reranker-base` (calibrated `[0, 1]` sigmoid scores), and apply Adaptive `k` (`min_k=8`, `max_k=12`, tail floor `max(0.01, 0.01 * top_score)`). On the 161-question golden set (`flow_v3_rerank_adaptive`), `Right clause` rose from **`83.8%` (`83/99`) to `88.9%` (`88/99`)** while `False clause` dropped from **`3.2%` (`2/62`) to `1.6%` (`1/62`)** with **`100.0%` (`91/91`) grounded citations**.
