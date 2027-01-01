# Decision 13: Should the two partial contracts (`doc_4857.txt`, `doc_5288.txt`) be included when guarded by `R6`/`R7` verification?

| | |
|---|---|
| Owner | Aayush Singh, Retrieval Owner |
| Kind | Measure |
| Belongs to | Requirement R3 / R5, link A & C of the pipeline |
| Status | decided on 2027-01-01 |

## 1. Why it matters to the desk

Two agreements in the handover (`doc_4857.txt` / `AGR-5927` and `doc_5288.txt` / `AGR-4169`) are truncated or missing final amendment text. Blanket exclusion forces the assistant to decline valid questions about clauses that *are* intact earlier in those files (such as `S01` on `doc_5288.txt` in the project brief, p. 12), whereas blind inclusion risks answering about missing clauses if the LLM guesses.

## 2. Options we considered

| Option | What it would cost |
|---|---|
| Exclude `partial_contracts/` permanently (`include_partial=False`) | Conservative baseline (`0/62` false clauses in `flow_v1`), but automatically declines `4` answerable golden questions (`G154`, `G155`, `G158`, `G159`), capping recall at `78/99` (`78.8%`). |
| Include `partial_contracts/` inside the `R6`/`R7` LangGraph flow (`include_partial=True`) | Recovers answerable clauses inside the intact portion (`G154`, `G155`, `G158`, `G159`), while relying on `src/flow.py` + `src/verify.py` to decline questions about missing/cut-off sections. |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| Project brief, p. 12 (`C2_W13_Build4_Project_Brief.pdf`) | Sample question `S01` quoting `doc_5288.txt` | `doc_5288.txt` contains real, answerable clauses in its intact prefix. |
| Data Owner handover & `docs/decisions/01_document_selection.md` | Partial-corpus trade-off (`doc_4857.txt`, `doc_5288.txt`) | Separate `partial_contracts/` in `data/clean/partial_contracts/` and test `include_partial=True` as one separate measured `R5` policy with Flow & Safety. |

## 4. What we tested ourselves

- **`flow_v1` (`include_partial=False`, `Hybrid k=8 + ContractRouter + R6/R7`)** on `golden/golden_set.jsonl` (`161` questions): `82/82` grounded (`100.0%`), `78/99` right clause (`78.8%` ± `4.1`), `4` wrong clause, `17` wrongly declined (including `G154`, `G155`, `G158`, `G159`), `0/62` false clause (`0.0%`) — `results/golden/flow_v1.json` (commit `5d9ea49`).
- **`flow_v2_partial` (`--include-partial`, `data/index_partial`, identical `Hybrid k=8 + ContractRouter + R6/R7`)** on the same `161` questions: **`88/88` grounded (`100.0%`), `83/99` right clause (`83.8%`), `3` wrong clause, `13` wrongly declined, `2/62` false clause (`3.2%`)** — `results/golden/flow_v2_partial.json` (`all_terms_pass: true`).
- Net change: **`+5` right clauses (`+5.0` pts, `> 1` SE)**, `-1` wrong clause, `-4` wrongly declined, with `False clause` staying at `3.2%` (well within the `≤ 15%` term).

## 5. What we chose, and why

We chose **`include_partial=True` for the guarded `R6`/`R7` final flow (`flow_v2_partial`)** while keeping `include_partial=False` for the `thin` baseline (`R3`). Once `ContractRouter`, `src/flow.py`, and `src/verify.py` are active, including `data/clean/partial_contracts/` lifts `Right clause` from `78.8%` to `83.8%` (`+5` clauses) and keeps `Grounded` at `100.0%` (`88/88`) and `False clause` at `3.2%` (`2/62`).

## 6. What we gave up, and what would change our mind

Including partial contracts nudged `False clause` from `0/62` (`0.0%`) to `2/62` (`3.2%`) and requires indexing with `--include-partial`. If future client policy strictly bans citing truncated files (`doc_4857.txt`, `doc_5288.txt`) even when the cited clause itself is intact, dropping `--include-partial` immediately reverts cleanly to `flow_v1` (`78.8%` right, `0.0%` false).

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | Malav Modi (flagged trade-off in Data Owner handover) & Aayush Singh (tested and measured `flow_v2_partial`) |
| Who argued for another option, and which one? | Conservative primary-only policy tested first as `flow_v1` (`include_partial=False`) |
| Who decided? | Aayush Singh |
| Who reviewed this record? | Pending PR review on `retrieval_owner_aayush` |

## 8. The answer in 60 seconds

Two contracts (`doc_4857.txt` and `doc_5288.txt`) are cut off near the end, so our baseline excluded them (`include_partial=False`). However, `doc_5288.txt` contains valid, intact clauses earlier in the file (like sample question `S01`), and excluding both cost us `4` answerable golden questions. Testing `--include-partial` inside our verified LangGraph flow (`flow_v2_partial`) as a single isolated `R5` change lifted `Right clause` from `78/99` (`78.8%`) to **`83/99` (`83.8%`)** while maintaining **`88/88` (`100.0%`) grounding** and **`2/62` (`3.2%`) false clauses**—passing every client term. We keep `include_partial=False` for the unverified `thin` baseline and enable `--include-partial` for the verified final flow.
