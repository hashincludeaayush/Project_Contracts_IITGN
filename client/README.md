# Files supplied by the client

Everything in this folder comes from the Partner Desk and is used exactly as supplied. Do not edit any file here. If you think a file or a term is wrong, raise a change request (below) and keep scoring with the official version until the client answers.

| File | What it holds |
|---|---|
| `frozen_test.jsonl` | The client's 100 acceptance questions: `qid`, `agreement_id` and the question as the desk wrote it |
| `sample_questions.jsonl` | Six questions with the client's labels shown, so that you can see what a label looks like |
| `accept.py` | The acceptance scorer the client will use on your system |
| `client_key.json`, `quote_index.bin` | The scorer's key, in hashed form. The scorer needs both files; nothing in them is meant to be read |

The scorer uses the Python standard library only. Run it from the repository root.

## The answers file

One JSON object per line, one line per question:

```
{"qid": "Q001", "route": "answer", "answer": "Either party may end it on 90 days' written notice.", "citations": [{"file": "doc_1234.txt", "quote": "words copied from the agreement"}]}
{"qid": "Q002", "route": "decline", "answer": "The agreement has no clause on renewal.", "citations": []}
```

- `route` is `answer` when a clause of the agreement settles the question, and `decline` when the agreement you were given has no clause on the point, or when its file cannot be read to that point. A decline is a correct answer when the clause is absent.
- An answer carries one to three citations. A quote is 5 to 120 words copied from the cited file. `file` is the file's name in the hand-over, such as `doc_1234.txt`.
- The scorer compares words only. Case, punctuation, line breaks and spacing do not matter; page headers, markup and broken words do.

## Commands

```
python client/accept.py check --pred results/golden/<system>.jsonl
python client/accept.py agree --file golden/golden_set.jsonl
python client/accept.py score --key golden/golden_set.jsonl --pred results/golden/<system>.jsonl --out results/golden/<system>.json
python client/accept.py register --file results/register_check.csv
python client/accept.py pii --log logs/llm_calls.jsonl
python client/accept.py test --pred results/final/<system>.jsonl --name <system>
```

`score` lists the outcome of every question of your golden set, which is where you find out why something failed. `test` scores the client's frozen test and prints totals only. It checks that the frozen test is the client's copy, saves `results/final/<system>.json`, and appends the run with your commit hash to `results/test_runs.log`. Commit before you run it.

## What the outcomes mean

| Outcome | Meaning |
|---|---|
| right clause | The agreement has a clause, you answered, and a quote of yours overlaps the clause the lawyers marked |
| wrong clause | The agreement has a clause and you answered, but no quote of yours overlaps it, or the quote is from another agreement's file |
| wrongly declined | The agreement has a clause and you declined |
| correct decline | The agreement has no clause on the point and you declined |
| false clause | The agreement has no clause on the point and you answered all the same |

## Change requests

The client's terms are an opening position. To propose a change, open a GitHub issue with the label `change-request` and give the term, the change you propose, and the evidence from your golden set, with its standard error. Scoring always uses the official terms. A change request is evidence that you thought about the client's risk; it never changes your numbers.
