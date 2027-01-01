# Decision 3: What happens to a question on which your two labellers disagree?

| | |
|---|---|
| Owner | Akhil Maliwal, Evaluation Owner |
| Kind | Settle |
| Belongs to | Requirement R4 (golden-set labelling) |
| Status | decided on 2027-01-01 |

## 1. Why it matters to the desk

The golden set is our yardstick for every retrieval, routing, and verification decision. If disagreements between two independent labellers are settled carelessly—by majority vote with a tie-break guess, dropping hard questions, or letting one labeller override the other without reading the contract—our metrics stop reflecting real desk questions (especially tricky drafting typos, negations, and partial files).

## 2. Options we considered

| Option | What it would cost |
|---|---|
| Drop every disputed question | Fast, and artificially raises agreement, but systematically deletes the hardest borderline clauses the desk actually asks about. |
| Default every disagreement to `decline` (conservative bias) | Cuts `false clause` risk in labels, but biases the golden set against real answerable clauses hidden in *Miscellaneous* or containing drafting typos. |
| Joint contract-text adjudication (both labellers re-read the file together and record the exact settling quote or absence) | Takes a few extra minutes per dispute, but produces auditable, clause-grounded labels while preserving the original blind labels in `labeller_1` and `labeller_2` for Cohen's kappa. |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| Project brief & `golden/README.md` | R4 labelling protocol and `accept.py agree` specification | Two members label blindly first; settle disagreements by reading the agreement together and preserve `labeller_1`, `labeller_2`, and final `expect`. |
| `client/README.md` & `golden/golden_set_questions.xlsx` (`Label_Answer_Key_Guide`) | Outcome definitions (`answer` vs `decline`) and edge-case rubric (explicit negations, drafting typos, partial/truncated files, external references) | Explicit negating clauses and typos inside a real clause count as `answer` with verbatim evidence; missing sections, external references, or truncated text count as `decline`. |

## 4. What we tested ourselves

- Ran `python client/accept.py agree --file golden/golden_set.jsonl` on all `161` golden questions: Labeller 1 said `decline` on `63`, Labeller 2 on `65`; raw agreement **`98%` (`157/161`)**, chance agreement **`52%`**, Cohen's kappa **`0.95`**.
- All **`4` disagreements** (`2.5%` of questions) were preserved with original blind labels and adjudicated against the cleaned contract files in `data/clean/contracts/` (all `4` resolved to `answer`):
  - **`G017`** (`AGR-9805`, `doc_3142.txt`): `labeller_1=decline`, `labeller_2=answer` → **`answer`**. Clause 12 ("TRANSFER OF INTELLECTUAL PROPERTY") explicitly grants "the first right of refusal to purchase the intellectual property for the products listed in Schedule A".
  - **`G040`** (`AGR-5343`, `doc_3939.txt`): `labeller_1=answer`, `labeller_2=decline` → **`answer`**. Section 5.3 specifies payment "within thirty (45) days of the date of invoice" (source-contract drafting discrepancy between word and numeral; the clause still explicitly settles payment timing).
  - **`G122`** (`AGR-8138`, `doc_8292.txt`): `labeller_1=answer`, `labeller_2=decline` → **`answer`**. Section 1 ("Form of Sponsorship") designates Tickets as "exclusive partner/source for sports, entertainment, and travel tickets".
  - **`G123`** (`AGR-8138`, `doc_8292.txt`): `labeller_1=answer`, `labeller_2=decline` → **`answer`**. Section 8 ("Miscellaneous") states the agreement is governed by "the laws of the State of California without reference to conflict of law principles thereof".
- Final distribution after adjudication: **`99` with a clause (`answer`), `62` without (`decline`)**.
- Note: `doc_8292.txt` arrived in the handover archive as UTF-16LE with BOM (`16,162` bytes raw vs `8,122` bytes cleaned), which explains why careful reading against `data/clean/contracts/` is essential.

## 5. What we chose, and why

We chose **joint contract-text adjudication with full retention of original blind labels**. Disputed questions are never dropped or defaulted to `decline`; both labellers re-read the cited agreement together, and a question is marked `answer` only if a verbatim 5–120 word clause settles it (`file` + `evidence` recorded), otherwise `decline`. This keeps Cohen's kappa honest while retaining hard real-world cases (`G017`, `G040`, `G122`, `G123`).

## 6. What we gave up, and what would change our mind

Joint adjudication adds manual review time and cannot catch shared blind spots where *both* labellers mistakenly agree on a wrong label. If a future round of labelling showed Cohen's kappa dropping below `0.70` (or frequent disputes over the same ambiguity type), we would pause labelling, tighten the rubric in `Label_Answer_Key_Guide`, and add a third-reviewer tie-break (e.g., Legal Counsel / teammate not involved in the first pass).

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | Akhil Maliwal (following R4 in `golden/README.md`) |
| Who argued for another option, and which one? | [TBD — confirm whether any teammate argued for dropping disputes or defaulting to `decline`] |
| Who decided? | Akhil Maliwal |
| Who reviewed this record? | [TBD — add reviewer name & PR link] |
| Blind labellers (`labeller_1` / `labeller_2`) | [TBD — confirm names of Labeller 1 and Labeller 2] |

## 8. The answer in 60 seconds

When our two independent labellers disagreed, we kept the question instead of dropping it or defaulting to `decline`, kept both original blind labels intact for Cohen's kappa, and settled the final label strictly by re-reading the cleaned contract text together. Across `161` golden questions, raw agreement was `98%` (`157/161`) and Cohen's kappa was `0.95`, leaving only `4` disagreements (`G017`, `G040`, `G122`, `G123`). All `4` turned out to have explicit clauses—such as a right of first refusal tucked in Clause 12 (`doc_3142.txt`) and a drafting typo `"thirty (45) days"` in Section 5.3 (`doc_3939.txt`)—so dropping them or auto-declining would have distorted our benchmark away from hard real clauses.
