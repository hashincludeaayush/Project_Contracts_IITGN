# Decision 2: How is an agreement cut into passages: by its clauses, by length, or both?

| | |
|---|---|
| Owner | Aayush Singh, Retrieval Owner |
| Kind | Settle |
| Belongs to | Requirement R3, link C of the pipeline |
| Status | decided on 2026-12-31 |

## 1. Why it matters to the desk

`client/accept.py` checks every cited quote (5 to 120 words) word-for-word against the original agreement file. If a chunk splits mid-clause without enough overlap, the retriever can surface half a provision (missing a notice period or exception) and cause either a wrong decline or an ungrounded answer; conversely, oversized chunks dilute embedding similarity and waste context tokens.

## 2. Options we considered

| Option | What it would cost |
|---|---|
| Recursive length splitting with boundary separators (`chunk_size=1500`, `chunk_overlap=150`) | Fast, zero extra embedding cost at split time; long multi-paragraph clauses (>1500 chars) can still split across chunks. |
| Clause/heading-aware splitting only (no length cap) | Keeps numbered sections whole, but contract formatting varies across 38 law firms and multi-page sections risk embedding dilution or truncation. |
| Semantic chunking (`SemanticChunker` + length cap) | Detects topic shifts via sentence embeddings, but adds an embedding pass over every sentence across 38 contracts before establishing a baseline. |

## 3. What we read

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| Project brief, pp. 3, 9, 10, 12 (`C2_W13_Build4_Project_Brief.pdf`) | Link C, Decision 2, and `accept.py` quote-matching rules | Quotes must be 5–120 verbatim words (80% 5-gram match); chunk boundaries must avoid mangling clauses. |
| [LangChain RecursiveCharacterTextSplitter docs](https://python.langchain.com/docs/how_to/recursive_text_splitter/) | Separator hierarchy (`\n\n`, `\n`, `. `, ` `) and `add_start_index=True` | Splitting on paragraphs/sentences before characters preserves clauses while guaranteeing exact character offsets (`start_offset`, `end_offset`). |

## 4. What we tested ourselves

- Verified all 38 primary contracts in `data/clean/contracts/corpus_manifest.json` after LF normalization (`38 checked, 0 SHA-256 mismatches`).
- Built the baseline Chroma index with `python -m src.retrieval.index --rebuild` (`chunk_size=1500`, `chunk_overlap=150`, `dimensions=768`) and ran a smoke check on `client/sample_questions.jsonl` (`python -m src.retrieval.run --questions client/sample_questions.jsonl --out results/sample_thin.jsonl`).
- On Day 3 (`R5`), also tested `SemanticChunker` (`min_chunk_size=500`, `percentile=95` + `1500/150` cap) on `thin_hybrid` (`thin_hybrid_sem`): `Right clause` dropped from `68/99` (`68.7%`) to `66/99` (`66.7%`), `wrongly_declined` rose `20 -> 22`, and `False clause` stayed `15/62` (`24.2%`), while chunk lengths shrank to avg `997` chars (`min=1`). Reverted and kept `recursive 1500/150`.
- Verified with `client/accept.py check` and `client/accept.py pii`: `S03` (`doc_2200.txt`, Clause `19.1`) matched verbatim (`100%` grounded); `S05` and `S06` declined cleanly; `S01` declined because `doc_5288.txt` is excluded in `partial_contracts/`; `S02` missed `doc_4861.txt` in global dense `k=4`; `S04` failed quote check due to missing `R7` verification; `accept.py pii` passed on all `20` logged calls (`0` PII hits).

## 5. What we chose, and why

For the `thin` baseline (`R3`), we chose `RecursiveCharacterTextSplitter` with `separators=["\n\n", "\n", ". ", " ", ""]`, `chunk_size=1500`, `chunk_overlap=150`, and `add_start_index=True` over LF-normalized clean text (`src/retrieval/index.py`). It keeps paragraphs and sentences intact where possible, adds zero extra embedding calls during splitting, and gives exact decoded character offsets for provenance and deduplication.

## 6. What we gave up, and what would change our mind

Clauses longer than 1500 characters can still span two chunks (mitigated by 150-character overlap), and `section_title` is left blank in the baseline. Once `golden/golden_set.jsonl` is merged, if clause-aware or semantic chunking beats this baseline by more than one standard error on `Right clause` in `docs/EVAL_LOG.md`, we will update the chunker and mark this decision `changed`.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | Aayush Singh |
| Who argued for another option, and which one? | None for the baseline (semantic/clause-aware alternatives deferred to Day 3 `R5` testing) |
| Who decided? | Aayush Singh |
| Who reviewed this record? | Harshvardhan Raj (PR #7, `408b117`) |

## 8. The answer in 60 seconds

For our Day 2 baseline, I chose `RecursiveCharacterTextSplitter` at `1500` characters with `150`-character overlap and paragraph/sentence separators (`\n\n`, `\n`, `. `) instead of pure clause regexes or `SemanticChunker`. Contract layouts vary across 38 law firms, so uncapped clause splitting risks huge chunks while semantic chunking adds upfront embedding cost before we have a baseline. Using `add_start_index=True` preserves paragraph boundaries and gives exact character offsets in `data/clean/contracts/`, and our smoke run on `sample_questions.jsonl` confirmed verbatim quote extraction works (`S03` Clause `19.1` in `doc_2200.txt`) with `0` PII leaked across `20` logged calls. If clause-aware or semantic chunking beats this by more than one standard error on our golden set, we will switch on Day 3.
