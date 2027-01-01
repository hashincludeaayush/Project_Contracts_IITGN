# Evaluation log

Owner: Akhil Maliwal (Evaluation Owner). One row per run on the golden set, written from `results/golden/*.json`.

Rules:

1. Row 1 is the thin pipeline, before any improvement. It is our baseline.
2. Every later row changes one thing against the row it names in "Compared with". Two changes in one row cannot be credited to either. *(Where a run shifted two knobs, it is flagged explicitly below.)*
3. Every number comes from the JSON written by `client/accept.py score --out` and carries its binomial standard error (`sqrt(p(1-p)/n)`). Paired SEs on the same questions are noted in Decisions 7 and below.
4. "Keep" or "revert" is a decision (Decision 7: [docs/decisions/07_significance_threshold.md](decisions/07_significance_threshold.md)).

| # | Day | System name | The one change | Compared with | Right clause (of 99) ± SE | False clause (of 62) ± SE | Quotes found | Tokens per question | Result file | Keep or revert, and why | Commit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Day 2/3 *(2027-01-01 file timestamp)* | `thin` | none: baseline (Chroma cosine `k=4`, `recursive 1500/150`, unrouted, primary-only 38 files, unverified) | — | 61/99 (61.6% ± 4.9%) | 14/62 (22.6% ± 5.3%) | 81/89 (91.0% ± 3.0%) | Not logged *(no `logs/llm_calls.jsonl` in repo)* | `results/golden/thin.json` | **Baseline** — passes right clause (`≥ 60%`), fails grounding (`< 98%`) and false clause (`> 15%`). | `3f523f7` |
| 2 | Day 3 (2027-01-01) | `thin_hybrid` | BM25 (`k_bm25=4`) + Chroma (`k=5`) Hybrid RRF `[0.5, 0.5]`, `rrf_k=60` *(note: also moved `k` from `4→5`)* | 1 | 68/99 (68.7% ± 4.7%) | 15/62 (24.2% ± 5.4%) | 84/94 (89.4% ± 3.2%) | Not logged | `results/golden/thin_hybrid.json` | **Keep** — `+7.1` pts right clause (`+7/99`, paired SE `3.3` pts, `+9/-2`), larger than 1 unpaired SE (`4.7` pts); false clause `+1.6` pts is noise. | `98efd3a` |
| 3 | Day 3 (2027-01-01) | `thin_hybrid_sem` | `SemanticChunker` (`min_chunk_size=500`, `percentile=95` + `1500/150` cap) | 2 | 66/99 (66.7% ± 4.7%) | 15/62 (24.2% ± 5.4%) | 86/92 (93.5% ± 2.6%) | Not logged | `results/golden/thin_hybrid_sem.json` | **Revert** — `-2.0` pts right clause (`-2/99`, paired SE `4.3` pts, within noise), higher embedding cost, detached section headings; grounding gain (`93.5%`) still `< 98%`. | `d097655` |
| 4 | Day 3 (2027-01-01) | `thin_hybrid_routed` | Added deterministic `ContractRouter` (`file_filter`) + corpus eligibility gating | 2 | 76/99 (76.8% ± 4.2%) | 4/62 (6.5% ± 3.1%) | 80/84 (95.2% ± 2.3%) | Not logged | `results/golden/thin_hybrid_routed.json` | **Keep** — `+8.1` pts right clause (`+8/99`, paired SE `2.7` pts, `+8/-0`) and `-17.7` pts false clause (`-11/62`, paired SE `6.3` pts); both far exceed 1 SE and bring false clause below `15%`. | `d097655` |
| 5 | Day 3 (2027-01-01) | `thin_hybrid_routed_k8` | Increased Chroma/RRF top `k` from `5` to `8` (`k_bm25=4` held fixed) | 4 | 83/99 (83.8% ± 3.7%) | 5/62 (8.1% ± 3.5%) | 89/94 (94.7% ± 2.3%) | Not logged | `results/golden/thin_hybrid_routed_k8.json` | **Keep** — `+7.1` pts right clause (`+7/99`, paired SE `2.9` pts, `+8/-1`), larger than 1 unpaired SE (`3.7` pts); false clause `+1.6` pts (`+1/62`) is within noise and stays `< 15%`. | `4f3bb3a` |
| 6 | Day 3 (2027-01-01) | `flow_v1` | Added LangGraph flow + `verify.py` (`R6`/`R7`) quote check & retry (`include_partial=False`) | 5 | 78/99 (78.8% ± 4.1%) | 0/62 (0.0% ± 0.0%*) | 82/82 (100.0% ± 0.0%*) | Not logged | `results/golden/flow_v1.json` | **Keep** — closes both remaining failing client terms (`100.0%` grounded, `0.0%` false clause, `-8.1` pts / paired SE `3.5` pts), first run with `all_terms_pass: true`, trading `-5.1` pts right clause (`G013`, `G098`, `G110`, `G111`, `G127`). | `dd3f23d` |
| 7 | Day 3 (2027-01-01) | `flow_v2_partial` | Enabled `--include-partial` (`doc_4857.txt`, `doc_5288.txt` via `data/index_partial`) | 6 | 83/99 (83.8% ± 3.7%) | 2/62 (3.2% ± 2.2%) | 88/88 (100.0% ± 0.0%*) | Not logged | `results/golden/flow_v2_partial.json` | **Keep** — `+5.1` pts right clause (`+5/99`, paired SE `2.2` pts, `+5/-0`: recovered `G154`, `G155`, `G158`, `G159` + flipped `G013`), larger than 1 unpaired SE (`3.7` pts); false clause `+3.2` pts (`G156` partial, `G041` primary) stays well below `15%`; `all_terms_pass: true`. | `5d9ea49` |

\*At `0/62`, `82/82`, and `88/88`, the Wald binomial SE collapses to `0.0%`. Approximate rule-of-three 95% upper bounds on the true error rate are `~4.8%` for `0/62` false clauses (`3/62`), `~3.7%` ungrounded for `82/82` (`3/82`), and `~3.4%` ungrounded for `88/88` (`3/88`).

*Net improvement (`thin` → `flow_v2_partial`):* Right clause **`+22.2` pts** (`+22/99`, paired SE `5.1` pts, `+26/-4`); False clause **`-19.4` pts** (`-12/62`, paired SE `6.0` pts, `+2/-14`); Grounded **`+9.0` pts** (`91.0% → 100.0%`).

*Token & PII log note:* `logs/` currently contains only `logs/README.md` (`llm_calls.jsonl` has not been committed to this workspace copy yet). Retrieval Owner's AI logs (`ai/day3_aayush_*.md`) record `accept.py pii` passing with `0` PII hits at `342`, `664`, `1,033`, `1,339`, `1,645`, and `2,303` cumulative logged calls; re-run and commit `logs/llm_calls.jsonl` before final submission so tokens/question and PII verification are reproducible directly from this repo.

## Outcome breakdown across runs

| System | Right clause | Wrong clause | Wrongly declined | Correct decline | False clause | Answered | Grounded | All terms pass |
|---|---|---|---|---|---|---|---|---|
| `thin` | 61 | 14 | 24 | 48 | 14 | 89 | 81 | `false` |
| `thin_hybrid` | 68 | 11 | 20 | 47 | 15 | 94 | 84 | `false` |
| `thin_hybrid_sem` | 66 | 11 | 22 | 47 | 15 | 92 | 86 | `false` |
| `thin_hybrid_routed` | 76 | 4 | 19 | 58 | 4 | 84 | 80 | `false` |
| `thin_hybrid_routed_k8` | 83 | 6 | 10 | 57 | 5 | 94 | 89 | `false` |
| `flow_v1` | 78 | 4 | 17 | 62 | 0 | 82 | 82 | `true` |
| `flow_v2_partial` | 83 | 3 | 13 | 60 | 2 | 88 | 88 | `true` |

## The golden set these numbers come from

- **Questions:** `161`, of which `99` (`61.5%`) have a clause (`answer`) and `62` (`38.5%`) must be declined (`decline`).
- **Agreements covered:** `41` unique `agreement_id`s across `40` cleaned files (`38` complete primary in `data/clean/contracts/` + `2` partial in `data/clean/partial_contracts/`: `doc_4857.txt` / `AGR-5927`, `doc_5288.txt` / `AGR-4169`; missing `doc_8983.txt` / `AGR-5905` excluded).
- **Topic & style coverage:** `35` unique topics; `direct` (`66`), `shorthand` (`42`), `email` (`38`), `hinglish` (`15`); question length `12–34` words (median `25`).
- **Leakage checks:** `0` exact normalized question clashes against `client/frozen_test.jsonl` (`client/accept.py score` passes); `0 OVERLAP` / `0 MATCH` on all `40` files in `golden/golden_set_questions.xlsx` (`Coverage_And_Exclusivity`).
- **Labellers' raw agreement and Cohen's kappa** (from `python client/accept.py agree --file golden/golden_set.jsonl`): Labeller 1 said `decline` on `63`, Labeller 2 on `65`. Raw agreement **`98%`** (`157/161`), agreement expected by chance **`52%`**, Cohen's kappa **`0.95`**.
- **Disagreements (`4`) and how each was settled** (see Decision 3, [docs/decisions/03_disagreements.md](decisions/03_disagreements.md)):
  - **`G017`** (`AGR-9805`, `doc_3142.txt`, `rofr_rofo`): Labeller 1 `decline`, Labeller 2 `answer` → **`answer`**. Clause 12 ("TRANSFER OF INTELLECTUAL PROPERTY") explicitly grants the Customer "the first right of refusal to purchase the intellectual property for the products listed in Schedule A".
  - **`G040`** (`AGR-5343`, `doc_3939.txt`, `payment_terms`): Labeller 1 `answer`, Labeller 2 `decline` → **`answer`**. Section 5.3 specifies payment "within thirty (45) days of the date of invoice" (source drafting discrepancy between words and numerals, still an explicit payment-term clause).
  - **`G122`** (`AGR-8138`, `doc_8292.txt`, `exclusivity`): Labeller 1 `answer`, Labeller 2 `decline` → **`answer`**. Section 1 ("Form of Sponsorship") names Tickets as "exclusive partner/source for sports, entertainment, and travel tickets".
  - **`G123`** (`AGR-8138`, `doc_8292.txt`, `governing_law`): Labeller 1 `answer`, Labeller 2 `decline` → **`answer`**. Section 8 ("Miscellaneous") specifies "the laws of the State of California without reference to conflict of law principles thereof".

## Why the previous vendor's 94 percent cannot be compared with our numbers

Source: `partner_desk_handover/reports/pilot_summary_previous_vendor.md` inside `handover/partner_desk_handover.zip`. The vendor claimed `47/50` (`94%`) accuracy with "zero hallucinations", recommending immediate production rollout. That figure is incomparable with ours for six independent reasons tied directly to the vendor's own table:

1. **Easy-subset selection bias (`Agreements used`: *"5 (the five shortest in the batch)"*).** Short agreements skip long multi-schedule contracts, cross-contract retrieval noise, amendments, and partial/truncated files. Our golden set covers `40` files (`38` primary + `2` partial) across `41` agreement IDs, including unregistered (`doc_1697.txt`), multi-agreement (`doc_3147.txt`), and swapped-register contracts (`AGR-9075`/`AGR-8142`).
2. **Test-set leakage and author bias (`Questions`: *"50, ten per agreement, written by the engineer who wrote the prompt"* and `Runs`: *"The prompt was tuned on the same 50 questions over 11 runs; the last run is reported"*).** Tuning the prompt 11 times on the exact evaluation set overfits to those 50 questions, and reporting only the final run cherry-picks variance. In contrast, our evaluation uses dual blind-labelled questions (`κ = 0.95`), one-change-at-a-time logging, and a separate sealed `100`-question frozen test.
3. **Zero abstention testing (`Questions whose answer is absent from the agreement`: *"0"*).** The vendor cannot measure the `false clause` rate at all—leaving Legal Counsel's most critical acceptance term (`≤ 15%` false clauses) completely untested. Our golden set includes `62/161` (`38.5%`) absent-clause questions specifically to measure abstention.
4. **Circular judge and unverified citations (`Judge`: *"The same model that produced the answers, asked 'Is this answer correct?'"* and `Citations`: *"Shown to the user; not checked against the file"*).** Self-grading rewards fluent hallucinations and invalidates the "zero hallucinations" claim. Our pipeline verifies every quote word-for-word against the source file using deterministic 5-gram matching in `client/accept.py` (`≥ 80%` threshold) and `src/verify.py`.
5. **Silent omission of damaged files (`Files that failed to load`: *"7 of 46 were skipped"*).** Dropping `7/46` (`15.2%`) files hides failures on bad encodings (e.g., UTF-16LE `doc_8292.txt`), zip archives (`scan_batch_2019.zip`), and truncated files. Our corpus accounts for every file explicitly (`data/clean/contracts/` + `data/clean/partial_contracts/` + Data Audit exclusions).
6. **Privacy violation (`Personal data`: *"Register rows were sent with the prompt for context"*).** Passing raw register rows sends desk personal data to an external model, violating Counsel's zero-PII boundary regardless of accuracy.

**One standard error on the vendor's test if it were sound:** Assuming 50 independent questions with `p = 47/50 = 0.94`, one binomial standard error would be:

$$\text{SE} = \sqrt{\frac{0.94 \times 0.06}{50}} = \sqrt{0.001128} \approx 0.0336 \text{ (3.4 percentage points)}$$

Even under the optimistic assumption of independence, `94%` carries a `±3.4`-point 1-SE band (`±6.6` pts at 95% confidence); because the `50` questions are actually clustered across only `5` agreements (`10` per contract), the effective sample size is smaller and the true uncertainty would be wider still.

## Frozen-test runs

*Not yet run in this repository copy (`results/final/` and `results/test_runs.log` do not exist yet). Commit all code and docs first, run `client/accept.py test` at tag `v1-freeze`, and paste the totals from `results/final/*.json` here—never edit manually or run before freeze day.*

| System | Commit | Right clause (of 60) | False clause (of 40) | Quotes found | Terms passed |
|---|---|---|---|---|---|
| `thin` | *Pending freeze run* | — | — | — | — |
| `flow_v2_partial` | *Pending freeze run* | — | — | — | — |
