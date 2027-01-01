# Decision 11: Which questions make a golden set that predicts the desk's test without copying it?

| | |
|---|---|
| Owner | Akhil Maliwal, Evaluation Owner |
| Kind | Argue |
| Belongs to | Requirement R4 (golden-set design and leakage prevention) |
| Status | decided on 2027-01-01 |

## 1. Why it matters to the desk

If the golden set only copies easy, clean questions (like the previous vendor's 5 shortest contracts with zero absent clauses), it gives false confidence and hides failures until the Partner Desk runs on real agreements. Conversely, peeking at or copying `client/frozen_test.jsonl` destroys our only honest measure of generalization (and `client/accept.py score` rejects exact duplicates).

## 2. Options we considered

| Option | What it would cost |
|---|---|
| Minimal R4 set (`24` questions, `10` agreements, `8` declines) | Fast to label, but huge standard error (`±10` pts on `n=24`), making it nearly impossible to distinguish real `+7`-pt RAG improvements from noise (Decision 7). |
| Clean-only primary-corpus set (`38` complete contracts, formal English only) | Easier to label, but skips the real hazards of the handover: Hinglish/shorthand/email styles, partial contracts (`doc_4857.txt`, `doc_5288.txt`), unregistered files (`doc_1697.txt`), and swapped register rows (`AGR-9075`/`AGR-8142`). |
| Full-coverage stratified set (`161` questions, `41` agreement IDs / `40` files, `35` topics, `4` desk styles, `38.5%` declines, topic-disjoint from frozen test) | Much larger blind-labelling effort (`2 × 161 = 322` independent labels), but cuts SE roughly in half (`~3.7–4.9` pts) and stress-tests every data hazard without copying frozen questions or topics. |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| `golden/README.md` & `client/README.md` | R4 minimums (`≥ 24` Qs, `≥ 10` agreements, `≥ 8` declines), non-copying rule, and `sample_questions.jsonl` | Keep `client/frozen_test.jsonl` sealed during development; write questions matching `mail/` desk phrasing; include real absent-clause questions. |
| `handover/partner_desk_handover.zip` (`mail/` and `reports/pilot_summary_previous_vendor.md`) | Real desk inquiry formats (email, shorthand, Hinglish) and flaws of the vendor's 5-contract / 0-decline pilot | Avoid shortest-file bias and 0%-decline tests; explicitly represent email, shorthand, and Hinglish styles alongside clean direct questions. |
| `docs/DATA_AUDIT.md` & `results/reconciliation_reviewed.csv` | Data Owner's inventory of 38 primary + 2 partial + 1 missing (`doc_8983.txt`) + 1 unregistered (`doc_1697.txt`) + 2 swapped (`AGR-9075`/`AGR-8142`) + multi-agreement file (`doc_3147.txt`) | Stratify questions across *every* available data condition so routing and abstention bugs surface during development. |

## 4. What we tested ourselves

- Audited `golden/golden_set.jsonl` and `golden/golden_set_questions.xlsx` (`Summary_Dashboard`, `Golden_Dataset`, `Coverage_And_Exclusivity`, `Frozen_Topics_Metadata`):
  - **Size & balance:** **`161` questions** — **`99` answerable (`61.5%`)** and **`62` decline (`38.5%`)**, matching the client's `60/40` frozen-test ratio (`60` with clause / `40` without) closely and exceeding R4 minimums (`≥ 24` Qs, `≥ 8` declines) by `6.7×` and `7.8×`.
  - **Agreement & file coverage:** **`41` unique `agreement_id`s** across **`40` cleaned files** (`38` primary in `data/clean/contracts/` + `2` partial in `data/clean/partial_contracts/`: `doc_4857.txt` / `AGR-5927` and `doc_5288.txt` / `AGR-4169`, `4` Qs each = `8` partial Qs). Missing file `doc_8983.txt` (`AGR-5905`) was excluded.
  - **Data-hazard stress cases:** `UNREG-1697` (`doc_1697.txt`, `4` Qs), swapped register entries (`AGR-9075`/`AGR-8142`, `8` Qs), `MULTI_AGR_FILE` (`doc_3147.txt` covering `AGR-1336` + `AGR-5619`, `5` Qs), `PARTY_MISMATCH` (`8` Qs), `DUPLICATE_REG_ROW` (`4` Qs).
  - **Desk style & topic diversity:** `35` unique topics across `direct` (`66`, `41.0%`), `shorthand` (`42`, `26.1%`), `email` (`38`, `23.6%`), and `hinglish` (`15`, `9.3%`). Word count: min `12`, median `25`, max `34`.
  - **Zero leakage:** `0` exact normalized question clashes against `client/frozen_test.jsonl` (enforced by `client/accept.py score` and independently checked), plus `0 OVERLAP` / `0 MATCH` on all `40` file rows in `Coverage_And_Exclusivity` (`104` frozen topic entries and `6` sample-question topics blocked from golden-set authoring; frozen question text intentionally omitted from the workbook).
  - **Labeller agreement:** `python client/accept.py agree --file golden/golden_set.jsonl` → `98%` raw agreement, Cohen's kappa **`0.95`**.

## 5. What we chose, and why

We chose a **`161`-question, `40`-file, `61.5% / 38.5%` answer-to-decline golden set** covering all available contracts (including partial, unregistered, swapped, and multi-agreement files) in four realistic desk styles (`direct`, `shorthand`, `email`, `hinglish`) while blocking frozen-test topics and keeping question text disjoint. A wrong decline wastes analyst minutes, whereas a false clause breaks Legal Counsel's trust—so matching the `60/40` decline share and covering messy real-world files predicts the desk's test much better than a tiny or clean-only set.

## 6. What we gave up, and what would change our mind

Labelling `161` questions independently took substantial effort, and blocking frozen-test topics (`104` entries) intentionally shifts our topic mix toward secondary clauses (e.g., `force_majeure`: `14`, `insurance`: `13`, `confidentiality`: `10`, `dispute_resolution`: `10`) with fewer questions on core exit/renewal clauses (`exclusivity`: `1`, `non_compete`: `1`, `post_termination`: `1`, `change_of_control`: `1`). That creates a **topic-distribution gap** between golden and frozen tests, which we will inspect immediately if the official `client/accept.py test` score differs from our `flow_v2_partial` golden score (`83.8%` right, `3.2%` false) by more than `2` SEs. Also, the golden set does not yet include missing-file (`doc_8983.txt`) queries or multi-contract aggregation queries.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | Akhil Maliwal |
| Who argued for another option, and which one? | [TBD — confirm whether anyone argued for a smaller 24–40 question set or primary-only coverage] |
| Who decided? | Akhil Maliwal |
| Who reviewed this record? | Aayush Singh (reviewed `golden/golden_set.jsonl` in PR #9, `3f523f7`); [TBD — reviewer for this decision doc] |

## 8. The answer in 60 seconds

To predict the Partner Desk's `100`-question test without copying it—and to avoid the previous vendor's 5-contract, 0-decline trap—I built a `161`-question golden set across `40` files (`41` agreement IDs), balanced `99` answerable (`61.5%`) to `62` decline (`38.5%`) to mirror the client's `60/40` split. It mixes direct, shorthand, email, and Hinglish desk phrasing across `35` topics and deliberately tests partial files, unregistered `doc_1697.txt`, swapped register rows (`AGR-9075`/`AGR-8142`), and multi-agreement `doc_3147.txt`. We verified `0` question clashes via `accept.py score`, blocked frozen-test topics in our workbook (`0 OVERLAP`), and reached Cohen's kappa `0.95` between independent labellers. The trade-off I accept is a shifted topic mix toward secondary clauses, which I will watch closely once we unseal the frozen test.
