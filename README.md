# <Product name>: exit and renewal answers for the Partner Desk

<One paragraph, three sentences at most. Who asks, what the assistant returns, and what it refuses to do. Write it last, when you have the numbers.>

Build 4, Cohort 2, IIT Gandhinagar PG Diploma in AI-ML and Agentic AI Engineering. Amul is named to make the scenario concrete; Amul did not supply this project or its data. The situation and every business figure are invented for teaching. The agreement texts come from CUAD v1 (The Atticus Project, CC BY 4.0).

## Where we stand against the client's terms

Frozen-test run at tag `v1-freeze`, commit `<hash>`, written by `client/accept.py test`. Copy the numbers from `results/final/*.json`; never type them from memory.

| System | Quotes found in the cited file, at least 98% | Right clause (of 60), at least 60% | False clause (of 40), at most 15% | Register contradictions found (of 14), at least 10 | Personal data in model calls, none |
|---|---|---|---|---|---|
| Thin pipeline | | | | | |
| Final flow | | | | | |

<One sentence: what you recommend the desk does next, and the single number that decides it.>

## How to run it

```
pip install -r requirements.txt
python src/build_corpus.py                                                                                              # rebuild the clean corpus from handover/partner_desk_handover.zip
python -m src.retrieval.index --include-partial --index-dir data/index_partial --rebuild                                # build the index (omit --include-partial and --index-dir for primary-only thin)
python -m src.retrieval.run --use-flow --include-partial --mode hybrid --rerank --reranker-model Cohere-rerank-v4.0-pro --adaptive-k --min-k 8 --max-k 12 --adaptive-min-score 0.50 --adaptive-rel-ratio 0.65 --index-dir data/index_partial --question "Can we terminate the Purolator agreement without cause?"  # ask one question (omit --reranker-model/--adaptive-* overrides for local BGE)
python -m src.retrieval.run --use-flow --include-partial --mode hybrid --rerank --reranker-model Cohere-rerank-v4.0-pro --adaptive-k --min-k 8 --max-k 12 --adaptive-min-score 0.50 --adaptive-rel-ratio 0.65 --index-dir data/index_partial --questions golden/golden_set.jsonl --out results/golden/flow_v4_cohere_rerank_adaptive.jsonl
python client/accept.py score --key golden/golden_set.jsonl --pred results/golden/flow_v4_cohere_rerank_adaptive.jsonl --out results/golden/flow_v4_cohere_rerank_adaptive.json
```

Observed runtime: `index --rebuild` takes ~15s (40 contracts), one live `flow_v4_cohere_rerank_adaptive` query takes ~19s, and the full 161-question golden run completes in ~7m 26s under Azure AI Foundry Sweden's `20,000 TPM / 20 RPM` limit (local `BAAI/bge-reranker-base` fallback is available by omitting `--reranker-model` / `--adaptive-*` overrides).

## Context

<Your context diagram: the people who use the assistant, the systems around it and the trust boundary, with one sentence on what may cross it.>

## The flow

<Your LangGraph diagram, exported to `docs/graph.png`, with one sentence per node.>

## The decisions behind it

<The three decisions a client should know about, one sentence each, with a link to its record in `docs/decisions/`. The full list is in `docs/DECISIONS.md`.>

## What we would not ship yet

<Three limits a client should know, each with the number or the example that shows it.>
