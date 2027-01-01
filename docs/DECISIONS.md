# Decision log

Twelve decisions in this build are yours to take. Nobody will take them for you, and the brief does not say which option is right. Each decision has one owner, and every member must be able to explain all twelve.

In the presentation and the viva, the panel picks decisions from this table and asks how you took them: the options you weighed, what you read, what you tested and who argued for what. Marks depend heavily on that justification: on the evidence behind the choice, and on whether you have understood it.

## How to use this file

1. On Day 1, write a member's name against every decision. The role column says whose area it is.
2. When you start on a decision, copy `docs/decisions/00_TEMPLATE.md` to a new file in the same folder, named with the number and a short name, for example `docs/decisions/06_search_method.md`.
3. Write the record on the day you take the decision, and change its status here in the same commit. A record written after the freeze from memory is easy to tell from one written on the day.
4. A decision can change. Keep the old record, set its status to `changed`, and say in section 6 what made you change it.
5. Add your own decisions from number 13. A team that finds a thirteenth decision and records it well has shown more than a team that stops at twelve.

## The three kinds

| Kind | What it means | What a good record shows |
|---|---|---|
| Settle | One option is usually right | That you found it, checked it on your own files or questions, and can say why |
| Measure | Two or more options are reasonable | That you tried them on your golden set and let the number decide |
| Argue | No option is right everywhere | That you chose from what a mistake costs the desk, and know what would change your mind |

## The twelve

Decisions 1 to 4 are due with the Day 2 gate, 5 to 8 with the Day 3 gate and 9 to 12 with the freeze.

| No. | Kind | Decision | Role | Member | Status | Record |
|---|---|---|---|---|---|---|
| 1 | Settle | Which files of the pack never reach the index, and by what rule? | Data Owner | Malav Modi | decided | [Document Selection and Filtering](decisions/01_document_selection.md) |
| 2 | Settle | How is an agreement cut into passages: by its clauses, by length, or both? | Retrieval Owner | Aayush Singh | decided | [Chunking Strategy](decisions/02_chunking.md) |
| 3 | Settle | What happens to a question on which your two labellers disagree? | Evaluation Owner | | open | |
| 4 | Settle | What does masking look for, in what order, and what would it miss? | Flow and Safety Owner | Harshvardhan Raj | open (team confirmation pending) | [Masking Policy](decisions/04_masking_policy.md) |
| 5 | Measure | What tells a real contradiction in the register from one fact written two ways? | Data Owner | Malav Modi | decided | [Register Reconciliation](decisions/05_register_reconciliation.md) |
| 6 | Measure | Keyword search, dense search or both, for agreement numbers and party names? | Retrieval Owner | Aayush Singh | decided | [Hybrid Search Method](decisions/06_search_method.md) |
| 7 | Measure | How large must a change be before you keep it? | Evaluation Owner | | open | |
| 8 | Measure | What checks a draft before it leaves, and how many tries does the flow get? | Flow and Safety Owner | Harshvardhan raj| decided | Draft Verification and Retry Policy|
| 9 | Argue | Some register rows are wrong. How far do you trust the register to pick the file for a question? | Data Owner | Malav Modi | decided | [Register Trust and Document Routing](decisions/09_register_trust.md) |
| 10 | Argue | How many passages reach the model, in what order, and what score is too weak to send? | Retrieval Owner | Aayush Singh | decided | [Retrieval Top-k and Cutoff](decisions/10_cutoff_and_k.md) |
| 11 | Argue | Which questions make a golden set that predicts the desk's test without copying it? | Evaluation Owner | | open | |
| 12 | Argue | When does the assistant decline? A wrong decline costs time, a false clause costs trust. | Flow and Safety Owner | Harshvardhan raj| decided | Decline Policy|
| 3 | Settle | What happens to a question on which your two labellers disagree? | Evaluation Owner | Akhil Maliwal | decided | [Disagreement Resolution](decisions/03_disagreements.md) |
| 4 | Settle | What does masking look for, in what order, and what would it miss? | Flow and Safety Owner | | open | |
| 5 | Measure | What tells a real contradiction in the register from one fact written two ways? | Data Owner | Malav Modi | decided | [Register Reconciliation](decisions/05_register_reconciliation.md) |
| 6 | Measure | Keyword search, dense search or both, for agreement numbers and party names? | Retrieval Owner | Aayush Singh | decided | [Hybrid Search Method](decisions/06_search_method.md) |
| 7 | Measure | How large must a change be before you keep it? | Evaluation Owner | Akhil Maliwal | decided | [Significance Threshold and Keep/Revert Rule](decisions/07_significance_threshold.md) |
| 8 | Measure | What checks a draft before it leaves, and how many tries does the flow get? | Flow and Safety Owner | | open | |
| 9 | Argue | Some register rows are wrong. How far do you trust the register to pick the file for a question? | Data Owner | Malav Modi | decided | [Register Trust and Document Routing](decisions/09_register_trust.md) |
| 10 | Argue | How many passages reach the model, in what order, and what score is too weak to send? | Retrieval Owner | Aayush Singh | changed | [Retrieval Top-k and Cutoff](decisions/10_cutoff_and_k.md) |
| 11 | Argue | Which questions make a golden set that predicts the desk's test without copying it? | Evaluation Owner | Akhil Maliwal | decided | [Golden Set Design](decisions/11_golden_set_design.md) |
| 12 | Argue | When does the assistant decline? A wrong decline costs time, a false clause costs trust. | Flow and Safety Owner | | open | |
| 13 | Measure | Should the two partial contracts (`doc_4857.txt`, `doc_5288.txt`) be included when guarded by `R6`/`R7` verification? | Retrieval Owner | Aayush Singh | decided | [Partial Corpus Inclusion Policy](decisions/13_partial_corpus_policy.md) |


Status is one of `open`, `decided` or `changed`. The record column holds the path of the record file.
