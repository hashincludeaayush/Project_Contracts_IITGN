# Logs

`llm_calls.jsonl` is written by `src/llm_log.py`, one line per call to a model, with everything that was sent. Commit the log of your final golden-set run and your frozen-test runs. Do not edit it by hand.

`python client/accept.py pii --log logs/llm_calls.jsonl` reads this file. An empty log fails, because nothing can be shown from it.
