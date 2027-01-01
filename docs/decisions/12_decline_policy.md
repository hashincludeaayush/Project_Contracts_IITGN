# Decision 12 — Decline Policy
**Decision:** When does the assistant decline? A wrong decline costs time, a false clause costs trust.

**Owner:** Flow and Safety Owner
**Member:** Harshvardhan Raj
**Kind:** Argue
**Proposed status:** Decided, subject to team confirmation

## 1. Question
Under what conditions should the assistant refuse to provide a substantive contract answer instead of risking an unsupported or unsafe response?

## 2. Options considered

1. Always attempt to answer, even when retrieval or verification is weak.
2. Decline whenever retrieval or verification encounters uncertainty.
3. Use explicit safety and retrieval failure conditions, verify generated citations, retry once, and decline when the required checks still fail.

## 3. Evidence and implementation examined
The R6 implementation in `src/flow.py` includes privacy, retrieval, draft, verify, release and decline nodes.

The workflow can decline when:

- The privacy gate blocks sensitive input.
- Retrieval produces no usable passages or encounters an error.
- Draft generation or structured parsing fails.
- Citation verification fails after the permitted retry.
- The model itself returns a decline.

The flow defaults to `max_retries=1`, permitting up to two draft attempts.

The retrieval implementation also supports eligibility and partial-contract controls. Partial contracts are excluded by default unless explicitly enabled.

## 4. Decision and rationale
**Chosen approach: decline when the system cannot satisfy the required safety, retrieval or citation-verification conditions.**

The system prioritizes avoiding false or unsupported contract clauses over always producing an answer.

A decline is appropriate when:

- Sensitive input is blocked by the privacy gate.
- No eligible evidence is available.
- The retrieval or drafting process fails.
- Required citation checks cannot be passed after the retry.

This is a deliberate safety trade-off: a decline may cost the desk additional time, but releasing a false contractual statement could damage trust and lead to incorrect decisions.

## 5. Trade-offs and limitations

- Some answerable questions may be declined because retrieval or verification is incomplete.
- A successful quote check does not establish semantic support or legal correctness.
- A model-generated decline may occur even where evidence exists.
- The system's reliability depends on the quality of the indexed corpus and retrieval results.
- The policy does not guarantee that every incorrect answer will be caught.

## 6. Who argued and who decided
**Discussion participants:** Aayush Singh and Harshvardhan Raj.

**Final decision-maker:** Harshvardhan Raj.

**Reason for final choice:** The team prioritized avoiding false contractual claims over maximizing the number of answered questions. The system therefore uses evidence and verification gates and declines when those gates cannot be satisfied.

## 7. Short viva answer
Our decline policy is based on the cost of mistakes in a contract desk. An incorrect clause can be more damaging than asking a user to clarify or consult the source. The assistant therefore declines on blocked sensitive input, unavailable evidence, retrieval or drafting failures, and unsuccessful citation verification after one retry. This is a safety-oriented trade-off, not a guarantee of legal correctness.
