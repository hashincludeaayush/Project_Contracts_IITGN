# Source code

Your pipeline lives here. Nothing in this folder is supplied except `llm_log.py`.

Suggested files, one owner each: `ingest.py` (R1), `register_check.py` (R2), `index.py` and `retrieve.py` (R3), `flow.py` (R6), `verify.py` (R7), `mask.py` (R8), `run.py` (answers a questions file and writes an answers file).

Every call to a chat model or an embedding model goes through `logged_call` in `llm_log.py`. A call that bypasses it cannot be shown to be clean.
