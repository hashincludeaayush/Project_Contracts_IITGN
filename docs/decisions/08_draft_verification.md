# Decision 08 — Draft Verification and Retry Policy
**Decision:** What checks a draft before it leaves, and how many tries does the flow get?

**Owner:** Flow and Safety Owner
**Member:** Harshvardhan Raj
**Kind:** Measure
**Proposed status:** Decided, subject to team confirmation

## 1. Question
How should the assistant verify generated answers and citations before releasing them to the user, and what should happen when verification fails?

## 2. Options considered

1. Release the model-generated answer without additional verification.
2. Verify citations against retrieved passages and the original source document.
3. Use verification with retries, followed by a decline if the answer still fails.

## 3. Evidence and implementation examined
The implementation uses:

- `src/flow.py` for the R6 LangGraph workflow.
- `src/verify.py` for original-source citation verification.
- `src/retrieval/run.py` for integration through the `--use-flow` execution path.

The flow performs privacy screening, retrieval, drafting, verification, and then release or decline.

The draft is parsed as structured JSON. Citation checks require the quoted text to occur in a retrieved passage from the cited file. The R7 verifier additionally checks the citation against the original handover source.

The verifier checks citation structure, filename safety, quote length and contiguous quote-token matching. Its supported quote length is 5–120 tokens.

## 4. Decision and rationale
**Chosen approach: verify the generated answer before release, retry once after failed verification, and decline if verification still fails.**

The default `max_retries=1` allows up to two draft attempts.

This approach was chosen because a generated answer should not be trusted merely because the model supplied a citation. The quote must be present in the relevant retrieved passage and pass the original-source check.

If verification does not pass after the permitted retry, the flow declines rather than releasing an answer with failed citation checks.

## 5. Trade-offs and limitations

- Verification adds processing time and may cause additional model calls.
- A genuine answer may be declined if its citation cannot pass the implemented checks.
- A quote appearing in the source does not prove that it semantically supports the answer.
- The current verifier checks textual authenticity and location, not full legal entailment or legal correctness.
- The retry policy is bounded to avoid repeatedly generating answers without resolving the verification failure.

## 6. Who argued and who decided
**Discussion participants:** Aayush Singh and Harshvardhan Raj.

**Final decision-maker:** Harshvardhan Raj.

**Reason for final choice:** The team chose a verification-first release policy with one retry because the cost of releasing an unsupported clause is greater than the inconvenience of declining an answer that cannot be verified.

## 7. Short viva answer
We implemented a verification-first workflow. The generated citation must match a retrieved passage from the cited file and pass the original-source quote check. If verification fails, the flow retries once and then declines. This reduces unsupported releases, although matching a quote does not prove that it supports the legal meaning of the answer.
