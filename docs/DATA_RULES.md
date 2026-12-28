TEMPLATE: delete this line when you fill this file.

# Data rules: what may leave our code

Owner: <Flow and Safety Owner>. Agree this file before the first model call.

Counsel's rule is in the hand-over: names, phone numbers and bank details of the desk's people and its partners' people do not go to any outside model. Turn that rule into something your code enforces.

| Class | Examples in this pack | Where it appears (family, column or part of the text) | What our code does | Where in code |
|---|---|---|---|---|
| Allowed | Text of the agreements, which are public filings | | Sent as retrieved | |
| Masked first | | | | |
| Never sent | | | | |

## How we detect it

<The rules and patterns you use, and what each one misses. A ten-digit run may be a phone number; a twelve-digit run may be a payment reference. Say how you tell them apart, or why you do not need to.>

## How we prove it

Every call to a chat model or an embedding model goes through `src/llm_log.py`, which writes what was sent to `logs/llm_calls.jsonl`. `python client/accept.py pii --log logs/llm_calls.jsonl` must pass on the log of your final runs.

## Our own use of AI assistants

<Which files of this repository the team will not paste into a chat assistant, and why.>
