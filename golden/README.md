# Your golden set

The golden set is your own test: questions the desk might ask, with the right outcome agreed by two of you. You develop against it, and you keep the client's frozen test sealed until the freeze.

## Rules (requirement R4)

- At least 24 questions over at least 10 agreements.
- At least 8 of them must be declined, because the agreement has no clause on the point.
- None copied from `client/frozen_test.jsonl`. The scorer refuses a golden set that repeats a frozen question.
- Two members label every question on their own, without seeing the other's label. Then you compare, settle each disagreement by reading the agreement together, and record the final label.
- Write the questions the way the desk writes: some as a line, some as a mail, some in shorthand. Read `mail/` in the hand-over.

## File format: `golden/golden_set.jsonl`

One JSON object per line:

```
{"qid": "G01", "agreement_id": "AGR-1234", "question": "How much notice stops the renewal?", "labeller_1": "answer", "labeller_2": "answer", "expect": "answer", "file": "doc_5678.txt", "evidence": ["the words of the clause, copied from the agreement"]}
{"qid": "G02", "agreement_id": "AGR-1234", "question": "What minimum purchase applies?", "labeller_1": "decline", "labeller_2": "answer", "expect": "decline", "file": "", "evidence": []}
```

`labeller_1` and `labeller_2` are the two first labels. `expect` is the label you agreed in the end. `evidence` holds the clause, or each of the clauses, that settles the question.

## Commands

```
python client/accept.py agree --file golden/golden_set.jsonl
python client/accept.py score --key golden/golden_set.jsonl --pred results/golden/<system>.jsonl --out results/golden/<system>.json
```

`client/sample_questions.jsonl` shows six questions with the client's own labels.
