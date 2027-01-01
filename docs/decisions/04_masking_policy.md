# Decision 04 — Masking Policy
**Decision:** What does masking look for, in what order, and what would it miss?

**Owner:** Flow and Safety Owner
**Member:** Harshvardhan Raj
**Kind:** Settle
**Proposed status:** Open, pending team confirmation

## 1. Question
How should the system identify and handle sensitive information in desk-side questions before those questions are sent to retrieval or an external language model?

## 2. Options considered

1. Send the original question directly to retrieval and the model.
2. Use a deterministic masking layer for known sensitive patterns.
3. Use a broader automated entity-recognition system to detect all possible personal and confidential information.

## 3. Evidence and implementation examined
The implementation in `src/mask.py` supports masking desk-side inputs:

- Email addresses using `[EMAIL]`.
- Recognized separated, Indian 2-5-5, and 10–18 digit phone-like patterns using `[PHONE]`.
- Configured personnel names using `[PERSON]`.
- Dotted or spaced first/last initials derived from configured multi-word names.
- Existing masking placeholders are preserved.
- Reviewed entity names can be protected through `CONTRACTS_PROTECTED_ENTITIES` or the function argument.

Personnel names can be supplied through `CONTRACTS_PERSON_NAMES` or an explicit approved-name list. The environment variable is a local configuration mechanism and must not be committed with real personnel information. A spaCy package alone is insufficient: no compatible English PERSON model is available in the project environment, and the implementation does not download one. The current fallback is deterministic configured-name and regex matching only.

The implementation also checks for supported credential-assignment patterns and explicitly labelled account fields containing 9–18 digit values.

Retrieval applies query masking before embedding search and reranking; the flow also masks the question before answer-model prompts. Shared call logging records the arguments supplied at those call sites. Public contract text is not masked as part of this desk-query policy; retrieved contract passages remain unchanged.

## 4. Decision and rationale
**Chosen approach: deterministic masking and screening before external model interaction.**

This approach provides a predictable local privacy gate without requiring an additional model call to identify sensitive information.

It also allows the team to configure personnel names without changing the core masking implementation.

The system should block inputs matching supported high-risk credential patterns and mask recognized personal information before proceeding.

## 5. Trade-offs and limitations

- Pattern-based detection cannot identify every possible form of personal or confidential information.
- Phone-like sequences of 10–18 digits are masked, including when they follow generic labels such as “reference”, “case”, “invoice”, or “ID”. Only clearly formatted `AGR-...` and `REF-...` identifier tokens are preserved; long numeric IDs without that explicit form may be masked as phones. Numeric ambiguity and unusual phone formats remain unavoidable with regex.
- Personnel-name detection depends on the configured list.
- Initials are derived only for configured multi-word names; other initials need to be configured explicitly.
- Protected legal entities must be reviewed and configured locally; this protection is not inferred automatically.
- No PERSON NER model is currently used, so unfamiliar names can pass through.
- Unknown names and unrecognized sensitive information may remain.
- Masking is not a guarantee that all sensitive information has been removed.

Therefore, the implementation must not be described as complete PII detection or a security certification.

## 6. Who argued and who decided
**Discussion participants:** Aayush Singh and Harshvardhan Raj.

**Final decision-maker:** Harshvardhan Raj.

**Reason for final choice:** The deterministic masking approach was selected as a practical, testable privacy control before external model interaction, while acknowledging its bounded coverage.

## 7. Short viva answer
We chose deterministic masking before retrieval and model calls. The system masks emails, recognized phone numbers and configured personnel names, and blocks certain credential patterns. We preferred this because it is locally controlled and predictable. However, it is not complete PII detection because unknown names and unrecognized formats can still pass through.
