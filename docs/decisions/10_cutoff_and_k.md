# Decision 10: How many passages reach the model, in what order, and what score is too weak to send?

| | |
|---|---|
| Owner | Aayush Singh, Retrieval Owner |
| Kind | Argue |
| Belongs to | Requirement R3 / R5, link C of the pipeline |
| Status | decided on 2027-01-01 |

## 1. Why it matters to the desk

Sending too few passages (`k`) misses valid clauses inside long contracts (`wrongly declined`), forcing desk analysts to read the full PDF themselves. Sending too many passages—or passing low-relevance hits from unrelated agreements—wastes tokens and increases `false clause` risk, which destroys Legal Counsel's trust.

## 2. Options we considered

| Option | What it would cost |
|---|---|
| `k=5` hybrid RRF (`k_bm25=4`, `score_threshold=None`) with `file_filter` | Lower prompt tokens and `6.5%` false clauses (`4/62`), but missed `15` primary-contract clauses (`76.8%` right clause). |
| `k=8` hybrid RRF (`k_bm25=4`, `score_threshold=None`) with `file_filter` | ~60% more context tokens per question, but lifted right clauses to `83.8%` (`83/99`) while keeping false clauses at `8.1%` (`5/62`). |
| Add a hard normalized-RRF `score_threshold` cutoff | Rank-based RRF assigns `1.0` to any #1 hit regardless of true cosine similarity; a naive RRF cutoff either filters nothing or drops valid single-hit matches. |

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

## 5. What we chose, and why

We chose **`k=8` passages (`k_bm25=4`, `k_chroma=8`), ordered by descending weighted RRF (`weights=[0.5, 0.5]`, `rrf_k=60`), with `score_threshold=None` when `file_filter` routing is active**. Increasing `k` from `5` to `8` inside a single routed contract recovered `+7` right clauses (`+7.0` pts, `~1.9` SE) to reach `83.8%` (`> 60%` term) while keeping `False clause` at `8.1%` (well under the `15%` term). Missing/ineligible files (`doc_8983.txt`, `doc_4857.txt`, `doc_5288.txt`) are rejected deterministically before any LLM call, and ungrounded/abstention errors are left to `src/verify.py` (`R7`) and `src/flow.py` (`R6`).

## 6. What we gave up, and what would change our mind

`k=8` sends more context tokens per question and nudged `False clause` from `4/62` to `5/62` (+1, within noise). Because RRF scores reflect rank rather than absolute cosine similarity, we do not apply a rank-score cutoff today; if unrouted global-fallback queries ever push `False clause` above `15%` inside `flow.py`, we will gate on underlying Chroma cosine similarity (`< 0.25`) or add a cross-encoder cutoff rather than thresholding RRF rank.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | Aayush Singh |
| Who argued for another option, and which one? | Aayush Singh (tested `k=5` and keeping `k_bm25=4` fixed before expanding `k` to `8`) |
| Who decided? | Aayush Singh |
| Who reviewed this record? | Pending PR review on `retrieval_owner_aayush` |

## 8. The answer in 60 seconds

Once `ContractRouter` narrows retrieval to the right contract, the main failure mode at `k=5` was missing clauses inside long agreements (`15` primary-contract clauses missed, `76.8%` right clause). Expanding `k` from `5` to `8` (while holding `k_bm25=4` and RRF `[0.5, 0.5]` rank order constant) lifted `Right clause` to **`83.8%` (`83/99`, `+7.0` pts / `~1.9` SE)** while holding `False clause` at **`8.1%` (`5/62`)**, well below the `15%` limit. We keep `score_threshold=None` because rank-based RRF does not calibrate absolute similarity, and inspecting all `5` false clauses confirmed they came from genuine contract sections (`Termination`, `Assignment`) where the LLM's own answer said *"No"*—best caught by Flow & Safety's `verify.py` and decline path (`R6`/`R7`), not a retrieval score cutoff.
