# Decision <number>: <the decision, written as a question>

| | |
|---|---|
| Owner | <name>, <role> |
| Kind | Settle, Measure or Argue |
| Belongs to | Requirement <R1 to R8>, and link <A to E> of the pipeline drawing where one applies |
| Status | open, decided on <date>, or changed on <date> |

Keep the record to one page. Write it yourself, on the day the decision is taken. You may be asked about any line of it.

## 1. Why it matters to the desk

Two or three sentences. If this is decided badly, what goes wrong, and for whom at the desk?

## 2. Options we considered

At least two. One line on what each would cost: time, money, accuracy, risk to the desk or work for the team.

| Option | What it would cost |
|---|---|
| | |
| | |

## 3. What we read

One row for each source that changed your thinking. A source is a page of documentation, a paper, a class note, a forum answer, someone else's repository or an AI chat. Give the link, or the file in `ai/` for a chat.

| Source, with its link | What we read or tried there | What we took from it |
|---|---|---|
| | | |
| | | |

## 4. What we tested ourselves

The test you ran on your own data, the number it gave, its standard error where it has one, and the commit or the row of `docs/EVAL_LOG.md` that holds it. For a Settle decision, a check on a few files or questions is enough. If you tested nothing, say so and say why.

## 5. What we chose, and why

Three sentences at most.

## 6. What we gave up, and what would change our mind

The cost of the choice, and the result or the situation in which you would choose differently.

## 7. Who

| | Member |
|---|---|
| Whose idea was the option we chose? | |
| Who argued for another option, and which one? | |
| Who decided? | |
| Who reviewed this record? | |

## 8. The answer in 60 seconds

Written by the owner in the owner's own words, as it would be said to an interviewer: the decision, the options, the evidence, the cost.

---

## Before you commit: a weak entry and a strong one

Delete this section from your copy.

| Section | Weak | Strong |
|---|---|---|
| What we read | "Searched online." | A named page with its link, the part of it you read, and one thing you took from it |
| What we tested | "It worked better." | The test, the number, its standard error and the commit that holds it |
| What we chose, and why | "It is the common choice." | What each option would cost the desk, and why this cost is the smaller one |
| What would change our mind | "Nothing." | A result or a situation that you can name |
| Who | "The team." | Names: whose idea, who disagreed, who decided |

An AI assistant may help you find sources, and that chat goes in `ai/` like any other. It does not write the record. Like the code you merge, the record is yours to explain unaided.

The form follows the architecture decision record that software teams keep (Michael Nygard, "Documenting Architecture Decisions", 2011), with two sections added for this build: what you read, and who.
