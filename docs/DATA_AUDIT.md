TEMPLATE: delete this line when you fill this file.

# Data audit

Owner: <Data Owner>. First version due at the Day 1 gate; it grows until the freeze.

The hand-over arrived broken in several ways, and nobody listed them for you. Record every kind of damage you find, with proof. A finding counts when a teammate can reproduce it from the "How we found it" column. Requirement R1 asks for at least eight different kinds.

## 1. What arrived

| Family | Files or rows received | Files or rows usable after ingest | Not usable, and why |
|---|---|---|---|
| Agreements (`contracts/`) | | | |
| Register (`register/`) | | | |
| Ledger (`finance/`) | | | |
| Mails (`mail/`) | | | |
| Reports (`reports/`) | | | |

## 2. Findings

| # | File or row | What is wrong | How we found it (command or script line) | What the ingest does about it | What it would have cost us (a number, or a question we would have got wrong) |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |

## 3. Questions to answer with a number

- How many agreement files does the register point to, and how many of those exist in the pack? Which files have no register row?
- Which files hold the same agreement twice, in full or nearly so? Which one do you index, and why?
- Does any file hold more than one agreement, or less than a whole one? How do you know?
- Is any file in `contracts/` not an agreement at all? What does your index do with it?
- After ingest, what are the shortest, median and longest agreement lengths in words?
- Which text in the pack was written to instruct a model rather than a person? What does your system do with it?

## 4. Source and licence

State where the agreement texts come from, under which licence, what the licence asks of you, and how your README cites it.
