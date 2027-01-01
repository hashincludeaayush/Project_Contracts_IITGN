# Decision 04 — Masking Policy
**Decision:** What does masking look for, in what order, and what would it miss?

**Owner:** Flow and Safety Owner
**Member:** Harshvardhan Raj
**Kind:** Settle
**Proposed status:** Decided, subject to team confirmation

## 1. Question
How should the system identify and handle sensitive information in desk-side questions before those questions are sent to retrieval or an external language model?

## 2. Options considered

1. Send the original question directly to retrieval and the model.
2. Use a deterministic masking layer for known sensitive patterns.
3. Use a broader automated entity-recognition system to detect all possible personal and confidential information.

## 3. Evidence and implementation examined
The implementation in `src/mask.py` supports masking:

- Email addresses using `[EMAIL]`.
- Recognized phone-number patterns using `[PHONE]`.
- Configured personnel names using `[PERSON]`.
- Existing masking placeholders are preserved.

Personnel names can be supplied through `CONTRACTS_PERSON_NAMES` or an explicit approved-name list.

The implementation also checks for supported credential-assignment patterns and explicitly labelled account fields containing 9–18 digit values.

The flow applies query masking before retrieval and model interaction. Public contract text is not masked as part of this desk-query policy.

## 4. Decision and rationale
**Chosen approach: deterministic masking and screening before external model interaction.**

This approach provides a predictable local privacy gate without requiring an additional model call to identify sensitive information.

It also allows the team to configure personnel names without changing the core masking implementation.

The system should block inputs matching supported high-risk credential patterns and mask recognized personal information before proceeding.

## 5. Trade-offs and limitations

- Pattern-based detection cannot identify every possible form of personal or confidential information.
- Phone-number patterns may produce false positives or miss unusual formats.
- Personnel-name detection depends on the configured list.
- Unknown names and unrecognized sensitive information may remain.
- Masking is not a guarantee that all sensitive information has been removed.

Therefore, the implementation must not be described as complete PII detection or a security certification.

## 6. Who argued and who decided
**Discussion participants:** Aayush Singh and Harshvardhan Raj.

**Final decision-maker:** Harshvardhan Raj.

**Reason for final choice:** The deterministic masking approach was selected as a practical, testable privacy control before external model interaction, while acknowledging its bounded coverage.

## 7. Short viva answer
We chose deterministic masking before retrieval and model calls. The system masks emails, recognized phone numbers and configured personnel names, and blocks certain credential patterns. We preferred this because it is locally controlled and predictable. However, it is not complete PII detection because unknown names and unrecognized formats can still pass through.
