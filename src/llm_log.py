"""Call log for every request your system sends to a model. Use it as it is.

Wrap each call to a chat model or an embedding model:

    from src.llm_log import logged_call
    reply = logged_call("grade", client.chat.completions.create, model=MODEL, messages=messages)
    vectors = logged_call("embed", embedder.embed_documents, texts=chunks)

logged_call runs the function with the keyword arguments you give, appends one line to
logs/llm_calls.jsonl with everything that was sent, and returns the function's result unchanged.
The client reads that log with:  python client/accept.py pii --log logs/llm_calls.jsonl
"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

LOG = Path(__file__).resolve().parent.parent / "logs" / "llm_calls.jsonl"
IST = timezone(timedelta(hours=5, minutes=30))


def logged_call(purpose, fn, **sent):
    """Run fn(**sent), record what was sent and how long it took, and return the result."""
    start = time.time()
    error = None
    try:
        return fn(**sent)
    except Exception as e:          # the failed call was still sent, so it is still logged
        error = repr(e)
        raise
    finally:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        record = {"when": datetime.now(IST).isoformat(timespec="seconds"), "purpose": purpose,
                  "seconds": round(time.time() - start, 2), "error": error, "sent": sent}
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
