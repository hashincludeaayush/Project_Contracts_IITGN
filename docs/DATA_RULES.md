# Data rules: what may leave our code

**Owner:** Harshvardhn raj (Flow & Safety Owner)

**Purpose:** Enforce the privacy boundary before any information is sent to an external chat or embedding model.

## 1. Data classification and handling

| Class | Examples in this pack | Where it appears | What our code does | Where in code |
|---|---|---|---|---|
| Allowed | Public contract text, contracting party/legal entity names, agreement IDs and relevant contract clauses | Agreement text and reviewed contract metadata; exact fields to be confirmed | May be sent when needed for retrieval or answering, subject to the rules below | `src/mask.py`, `src/retrieve.py`, `src/flow.py` |
| Masked first | Names of desk personnel and partner personnel, their personal phone numbers and email addresses | Contract text, correspondence and relevant records; exact locations to be confirmed | Replace with stable placeholders before any external model or embedding call | `src/mask.py` |
| Never sent | Bank account details, banking credentials, API keys, passwords, access tokens and other authentication secrets | Financial records, configuration files and other sensitive material | Exclude from model inputs. Do not rely on masking alone to make these safe | `src/mask.py`, input filtering and flow safeguards |

### Contracting party names

Names of contracting parties and legal entities are not masked merely because they identify a party. They are important for identifying the parties to an agreement and determining contractual eligibility.

If a registered legal entity name contains an individual's name, it must be treated as a legal entity identifier rather than automatically masked. The distinction must be maintained carefully.

### Contract text versus desk-side inputs

**Public agreement text:** Preserve public CUAD contract text as-is, including individual names printed in the agreements, such as signatories, officers and witnesses. Contract text is used as the source for retrieval and verbatim citation verification. Masking names inside contract text could change the original wording and interfere with quote verification.

**Desk-side inputs:** Before any external chat or embedding model call, mask individual person names in desk questions, emails, register fields and ledger fields using `[PERSON]`. This applies regardless of whether the person is acting in an official capacity.

**Preserve:** Company and organisation names needed to identify agreements, and agreement IDs such as `AGR-4169`.

**Detection limitations:** Person-name detection may miss single-word names, unfamiliar spellings, initials or formatting variations. It may also incorrectly mask part of an organisation name, particularly where a company name contains a person's name. Regex alone cannot reliably detect all human names. These limitations must be covered by tests and documented; passing the PII acceptance check does not establish perfect detection.

### Contact information and user-facing answers

Personal contact information belonging to desk or partner personnel must never be sent to an outside model.

If a user requests contact information and the information is available in the repository, the application may retrieve it locally and return it directly through an authorized user-facing path. The contact information must not be included in a model prompt, embedding request or model-call log.

Displaying information to an authorized user and sending information to an external model are separate operations.

## 2. How we detect it

The masking layer will be implemented in `src/mask.py` through a common `mask_text(text)` function.

Detection rules:

1. **Email addresses:** Detect email-shaped strings using a regular expression and replace them with `[EMAIL]`.
2. **Phone numbers:** Detect phone-like sequences, including optional country codes, spaces, hyphens and parentheses. Replace detected personal phone numbers with `[PHONE]`.
3. **Personnel names:** Use an approved local list of desk and partner personnel, supplemented by locally executed name detection where available. Replace detected personnel names with `[PERSON]`.
4. **Bank details and credentials:** Detect known bank-account formats and credential patterns where possible. Sensitive financial information and secrets must be excluded rather than assumed safe after a simple regex replacement.
5. **Contracting party names:** Preserve reviewed legal entity names and contracting party identifiers. Do not mask these merely because they contain a person's name.
6. **Agreement identifiers:** Preserve agreement IDs such as `AGR-4169` when they are needed for contract lookup.

### Detection limitations

Regex detection cannot reliably distinguish every phone number from every payment reference or other numeric identifier. A ten-digit sequence may have more than one meaning.

Name detection can miss spelling variations, initials, abbreviations and names not included in the approved personnel list. It can also produce false positives.

The system must document these limitations and test representative examples. It must not claim perfect PII detection.

The masking function must be idempotent: applying it twice to already-masked text must not change the result.

## 3. Where masking happens

Masking must occur before any external model call.

- User questions must be masked before being passed to the chat model or embedding model.
- Retrieval must use the shared masking function through `mask_query()` in `src/retrieve.py`.
- All model calls must use the shared logged interfaces in `src/llm_client.py`.
- Raw personal information must not be placed in model-visible prompts or embedding inputs.
- Retries must follow the same masking rules as the original call.

The logger is an audit mechanism, not a masking mechanism. It records the arguments sent to the model, including failed calls.

## 4. How we prove it

Every call to a chat model or an embedding model goes through `src/llm_log.py`, which writes what was sent to `logs/llm_calls.jsonl`. `python client/accept.py pii --log logs/llm_calls.jsonl` must pass on the log of your final runs.

Masking unit tests must also cover:

- Email addresses.
- Phone numbers.
- Desk and partner personnel names.
- Preservation of contracting party names and agreement IDs.
- Sensitive financial information and secrets.
- Already-masked placeholders.
- Repeated masking (idempotency).

## 5. Our own use of AI assistants

The team must not paste the following into external AI assistants:

- `.env` files or any file containing API keys, passwords or access tokens.
- Raw personal contact information belonging to desk or partner personnel.
- Unmasked sensitive financial records, bank details or credentials.
- Private source records containing personal information unless they have first been appropriately sanitized and sharing is authorized.

Code, synthetic test cases and sanitized examples may be shared when they do not expose protected information.

The team must review files before sharing them and must not assume that a file is safe merely because it is part of the project repository.
