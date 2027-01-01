# Decision 7: How large must a change be before you keep it?

| | |
|---|---|
| Owner | Akhil Maliwal, Evaluation Owner |
| Kind | Measure |
| Belongs to | Requirement R5 (single-variable evaluation and keep/revert discipline) |
| Status | decided on 2027-01-01 |

## 1. Why it matters to the desk

With a finite golden set (`n=99` answerable clauses, `n=62` absent clauses), small score swings of 1–3 percentage points can come purely from sampling noise or LLM non-determinism. Keeping every tiny uptick piles on complexity, cost, and latency without real accuracy gains; conversely, demanding an unrealistically strict threshold (such as 99% significance on a tiny dataset) causes us to reject improvements that genuinely save analyst time.

## 2. Options we considered

| Option | What it would cost |
|---|---|
| Keep any positive change (`> 0` points) | Maximizes overfitting to golden-set noise and rewards unnecessary complexity (such as extra embedding calls). |
| Require gain > **`1` unpaired binomial SE** (or `≥ 2` paired SEs on the same questions) **with no term regression**, plus revert complexity that moves backward or within noise | Balances statistical discipline with our sample size (`n=99` → 1 SE ≈ `3.7–4.9` pts; `n=62` → 1 SE ≈ `2.2–5.4` pts; paired SEs on shared questions are smaller, `1.6–4.8` pts). |
| Require non-overlapping 95% confidence intervals (`> 2.8` unpaired SEs, ~`12–14` pts on `n=99`) | Almost impossible for any single incremental RAG change to pass on `n=99`, forcing us to reject genuine `+7`-point wins like Hybrid RRF or `k=8`. |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| `client/accept.py` (`se(p, n)`) & `client/README.md` | Binomial standard error printed next to every verdict: $\sqrt{p(1-p)/n}$ | Every reported rate carries its 1-SE bar; note Wald SE collapses to `0.0%` at `0/62` or `88/88`, so rule-of-three (`3/n`) upper bounds apply at extremes. |
| `docs/EVAL_LOG.md` & Project brief (`R5`) | One-change-at-a-time experiment log and keep/revert decision rule | Compare every run against one named baseline row, check whether the move exceeds golden-set noise, and record paired question flips alongside marginal SEs. |

## 4. What we tested ourselves

Applied the rule across all `7` runs in `results/golden/*.json` (`n=161`: `99` with clause, `62` without):

| Transition | Δ Right clause (`n=99`) | Unpaired SE (target) | Paired SE (`+gains/-losses`) | Δ False clause (`n=62`) | Grounded | Decision |
|---|---|---|---|---|---|---|
| `thin` → `thin_hybrid` | **`+7.1` pts** (`+7/99`) | `4.7` pts | `3.3` pts (`+9/-2`) | `+1.6` pts (`+1/62`, pSE `4.8`) | `91.0% → 89.4%` | **Keep** (`> 1` SE & `> 2` paired SEs) |
| `thin_hybrid` → `thin_hybrid_sem` | **`-2.0` pts** (`-2/99`) | `4.7` pts | `4.3` pts (`+8/-10`) | `0.0` pts (`0/62`, pSE `6.0`) | `89.4% → 93.5%` | **Revert** (within noise, negative right-clause move, extra cost) |
| `thin_hybrid` → `thin_hybrid_routed` | **`+8.1` pts** (`+8/99`) | `4.2` pts | `2.7` pts (`+8/-0`) | **`-17.7` pts** (`-11/62`, pSE `6.3`) | `89.4% → 95.2%` | **Keep** (`1.9` SE & `2.95` paired SEs on right; `-2.8` pSE on false) |
| `thin_hybrid_routed` → `thin_hybrid_routed_k8` | **`+7.1` pts** (`+7/99`) | `3.7` pts | `2.9` pts (`+8/-1`) | `+1.6` pts (`+1/62`, pSE `1.6`) | `95.2% → 94.7%` | **Keep** (`> 1.9` SE & `> 2.4` paired SEs on right; false `8.1% ≤ 15%`) |
| `thin_hybrid_routed_k8` → `flow_v1` | `-5.1` pts (`-5/99`) | `4.1` pts | `2.2` pts (`+0/-5`) | **`-8.1` pts** (`-5/62`, pSE `3.5`) | **`94.7% → 100.0%`** | **Keep** (hard-term gate: first run passing all 3 client terms!) |
| `flow_v1` → `flow_v2_partial` | **`+5.1` pts** (`+5/99`) | `3.7` pts | `2.2` pts (`+5/-0`) | `+3.2` pts (`+2/62`, pSE `2.2`) | `100.0% → 100.0%` | **Keep** (`> 1.3` SE & `2.3` paired SEs; `all_terms_pass: true`) |

Note on `flow_v1` → `flow_v2_partial` paired inspection: `4` recovered clauses came directly from partial files (`G154`, `G155`, `G158`, `G159`), `1` primary clause flipped right (`G013`), and `2` flipped false (`G156` partial, `G041` primary—showing minor LLM run variance of ~1–2 questions even on untouched contracts).

## 5. What we chose, and why

We keep a change only when **(a)** it satisfies a hard client term failure (as `flow_v1` did for grounding `≥ 98%` and false clause `≤ 15%`), **or (b)** its gain on the primary metric exceeds **`1` unpaired SE** (about `3.7–4.9` points on `n=99`, roughly **`≥ 2` paired SEs** when comparing the same questions) without breaking any client term. Any change smaller than `1` SE that adds cost, latency, or complexity—such as `thin_hybrid_sem` (`-2.0` pts)—is reverted.

## 6. What we gave up, and what would change our mind

A `1`-SE threshold (roughly ~`84%` one-sided confidence) still leaves a small chance of keeping a lucky run, especially when LLM outputs drift by 1–2 questions (`G013`, `G041`). Also, Wald SE hits `0.0%` at `0/62` (`flow_v1`) and `88/88` (`flow_v2_partial`), where rule-of-three 95% upper bounds are still `~4.8%` false clause and `~3.4%` ungrounded. If our test set grew larger (`n ≥ 300`) or we ran repeated trials per configuration, we would tighten the gate to `≥ 2` unpaired SEs (95% confidence) and average across multiple seeds.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | Akhil Maliwal (aligned with R5 & Aayush Singh's `> 1 SE` checks in Decisions 2, 6, 10, 13) |
| Who argued for another option, and which one? | [TBD — confirm whether any teammate argued for a stricter 2-SE / 95% CI rule] |
| Who decided? | Akhil Maliwal |
| Who reviewed this record? | [TBD — add reviewer name & PR link] |

## 8. The answer in 60 seconds

I set our keep/revert rule to match the noise floor of our golden set (`n=99` answerable, `n=62` absent): a change must either close a failing client term (like `flow_v1` pushing grounding from `94.7%` to `100.0%` and false clauses to `0.0%`) or beat its comparison row by more than one standard error (`~3.7–4.9` points unpaired, or `~2` paired SEs on the exact same questions) without breaking another term. On our runs, that cleanly kept Hybrid RRF (`+7.1` pts), routing (`+8.1` right / `-17.7` false), `k=8` (`+7.1` pts), and partial inclusion (`+5.1` pts), while reverting `SemanticChunker` (`-2.0` pts, within noise and higher cost). I also track rule-of-three upper bounds when Wald SE collapses to `0.0%` at `0/62` or `88/88`.
