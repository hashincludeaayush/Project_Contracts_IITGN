# Decision 6: Keyword search, dense search or both, for agreement numbers and party names?

| | |
|---|---|
| Owner | Aayush Singh, Retrieval Owner |
| Kind | Measure |
| Belongs to | Requirement R3 / R5, link C of the pipeline |
| Status | decided on 2027-01-01 |

## 1. Why it matters to the desk

Desk questions routinely mix informal phrasing (*"walk away without a reason"*) with exact proper nouns, counterparty names (*Purolator*, *Fonterra*, *Premier Nutrition*), and agreement IDs (`AGR-4169`). Dense embeddings alone miss exact names and rare identifiers across 38 contracts, while keyword search alone misses paraphrased legal concepts—costing the desk missed clauses (`wrongly declined`) or answers pulled from the wrong contract (`wrong clause`).

## 2. Options we considered

| Option | What it would cost |
|---|---|
| Dense search only (`Chroma` cosine similarity, `k=4`) | Simple, handles synonyms, but misses exact counterparty names/identifiers across 38 contracts (`61/99` right clause). |
| Keyword search only (`BM25Okapi`) | Strong on exact names and terms, but fails when desk wording shares no vocabulary with the contract clause. |
| Hybrid RRF (`BM25Okapi k=4` + `Chroma k=5`, `weights=[0.5, 0.5]`, `rrf_k=60`, top `k=5`) | Combines lexical and semantic ranking; slightly more prompt tokens at `k=5` and needs rank-fusion tuning/cutoffs. |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| Project brief, pp. 3, 9, 10, 16 (`C2_W13_Build4_Project_Brief.pdf`) | Link C, Decision 6, and Cormack, Clarke & Büttcher (2009) RRF citation | Combine lexical and dense search with Reciprocal Rank Fusion (`1 / (rank + 60)`) instead of raw score addition. |
| [LangChain EnsembleRetriever / BM25 guide](https://python.langchain.com/docs/how_to/ensemble_retriever/) | Equal-weight `[0.5, 0.5]` RRF fusion (`BM25 k=4` + `Chroma k=5`) | Adapted into `src/retrieval/retrieve.py` using `rank_bm25.BM25Okapi` so `file_filter` and `include_partial` apply to both retrievers. |

## 4. What we tested ourselves

- **Baseline (`thin`, Chroma `k=4`)** on `golden/golden_set.jsonl` (`161` questions: `99` with clause, `62` without): `61/99` right clause (`61.6%`), `14` wrong clause, `24` wrongly declined, `14/62` false clause (`22.6%`), `81/89` grounded (`91.0%`) — `results/golden/thin.json` (commit `98efd3a`).
- **Hybrid RRF (`thin_hybrid`, `BM25 k=4` + `Chroma k=5`, `weights=[0.5, 0.5]`, `rrf_k=60`, top `5`)** on the same `161` questions: `68/99` right clause (`68.7%` ± `4.7` pts), `11` wrong clause, `20` wrongly declined, `15/62` false clause (`24.2%` ± `5.4` pts), `84/94` grounded (`89.4%` ± `3.2` pts) — `results/golden/thin_hybrid.json`.
- `python client/accept.py pii --log logs/llm_calls.jsonl` passed on all `664` logged calls (`0` PII hits).
- Net gain on `Right clause`: **`+7` clauses (`+7.1` percentage points)**, exceeding the `4.7`-point standard error (`~1.5 SE`).

## 5. What we chose, and why

We chose **Hybrid RRF (`BM25Okapi k=4` + `Chroma similarity k=5`, `weights=[0.5, 0.5]`, `rrf_k=60`, top `5`)** as the default mode in `src/retrieval/retrieve.py`, while keeping `--mode thin` intact for baseline comparison. Fusing keyword and dense rankings lifted `Right clause` from `61/99` (`61.6%`) to `68/99` (`68.7%`)—a real `+7.1`-point improvement larger than the `4.7`-point standard error—cutting both `wrong_clause` (`14 -> 11`) and `wrongly_declined` (`24 -> 20`).

## 6. What we gave up, and what would change our mind

Moving to `k=5` hybrid RRF uses slightly more context tokens and did not reduce `False clause` (`24.2%` vs `22.6%`) because global retrieval still lacks candidate-file routing (`file_filter`), score cutoffs (Decision 10), and `R7` quote verification (`src/verify.py`). Also note `thin_hybrid` changed both fusion mode and `k=4 -> 5`; we will isolate `k` and score thresholds in Decision 10, and if `k=4` or a different weight split outperforms `(0.5, 0.5)` by more than 1 SE, we will update this decision.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | Aayush Singh |
| Who argued for another option, and which one? | None (dense-only `--mode thin` kept runnable for baseline & freeze comparison) |
| Who decided? | Aayush Singh |
| Who reviewed this record? | Pending PR review on `retrieval_owner_aayush` |

## 8. The answer in 60 seconds

To handle both exact counterparty names/agreement numbers and paraphrased legal questions, I chose **BM25 + Chroma Hybrid Reciprocal Rank Fusion** (`BM25Okapi k=4` + `Chroma similarity k=5`, `[0.5, 0.5]` weights, `rrf_k=60`, returning top `5`) over dense-only or keyword-only search. On our `161`-question golden set, plain Chroma scored `61/99` right clauses (`61.6%`), while Hybrid RRF scored `68/99` (`68.7%` ± `4.7` pts)—a `+7.1`-point gain larger than one standard error—reducing wrong-clause errors from `14` to `11` and wrong declines from `24` to `20`. It did not yet fix false clauses (`24.2%`), which we will address next via candidate-file routing, Decision 10 score cutoffs, and Flow & Safety's `verify.py`.
