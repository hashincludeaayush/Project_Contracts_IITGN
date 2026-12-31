"""Mask personal data in desk-side inputs before external model calls.

This module is for desk questions, correspondence, register fields, and ledger
fields only. Do not apply it to public CUAD contract text, contract chunks,
indexing, or document-embedding inputs: public agreement text (including
printed signatories, officers, and witnesses) must remain unchanged for
retrieval and verbatim citation verification.

Configure approved desk/partner personnel locally with the
``CONTRACTS_PERSON_NAMES`` environment variable, separating names with ``|``.
For example, a local environment could contain synthetic test names. Do not
commit real personnel names or secrets in this module or in tests. Callers may
also pass an explicit iterable to :func:`mask_text`.

Detection is intentionally bounded, not comprehensive. Single-word names,
initials, unfamiliar spellings, and formatting variants may be missed; name
matching can also produce false positives. Phone-shaped numbers can be payment
references or other identifiers. Account screening is limited to explicitly
labeled account fields; even those labels can refer to non-bank identifiers.
The screening helper detects only documented high-risk patterns; uncertain
financial material and unsupported secrets must be excluded or manually
reviewed, not assumed safe.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable

_PLACEHOLDER_RE = re.compile(r"\[(?:PERSON|EMAIL|PHONE)\]", re.IGNORECASE)
_EMAIL_RE = re.compile(
    r"(?<![A-Z0-9.!#$%&'*+/=?^_`{|}~-])"
    r"[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?"
    r"(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+"
    r"(?![A-Z0-9-])",
    re.IGNORECASE,
)
# Require conventional separators in the local number, so bare numeric
# references and agreement IDs are left alone. A callback enforces 10–15 total
# digits, including any optional country code.
_PHONE_RE = re.compile(
    r"(?<![A-Z0-9])(?:\+\d{1,3}[ .-]?)?"
    r"(?:\(\d{2,4}\)[ .-]?|\d{2,4}[ .-])"
    r"\d{3,4}[ .-]\d{3,4}(?![A-Z0-9])",
    re.IGNORECASE,
)
# Only flag 9–18 digit runs explicitly labeled as account fields. A labeled
# payment/reference field can still false-positive; bare runs are not enough
# evidence to block, and unusual account formats can be missed.
_ACCOUNT_RE = re.compile(
    r"(?i)\b(?:bank\s+)?account(?:\s+(?:number|no\.?))?\s*[:#=-]\s*"
    r"\d{9,18}(?!\d)"
)
_CREDENTIAL_RE = re.compile(
    r"(?i)\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|"
    r"password|passwd|secret[_-]?key)\b\s*[:=]\s*"
    r"(?:['\"])?[A-Za-z0-9_./+=-]{8,}"
)


def _configured_names() -> tuple[str, ...]:
    """Read locally configured approved names, never from a tracked list."""
    return tuple(
        name.strip()
        for name in os.environ.get("CONTRACTS_PERSON_NAMES", "").split("|")
        if name.strip()
    )


def mask_text(text: str, approved_names: Iterable[str] | None = None) -> str:
    """Mask emails, phone-like strings, and locally approved personnel names.

    ``approved_names`` can be supplied by the caller; otherwise the local
    ``CONTRACTS_PERSON_NAMES`` environment variable is used. Matching is
    case-insensitive and bounded to whole words. Known legal-entity names
    containing a personnel name should be omitted from the approved list or
    handled by the caller's reviewed input policy.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")

    # Temporarily protect existing placeholders so normalization is idempotent.
    protected: list[str] = []

    def protect(match: re.Match[str]) -> str:
        protected.append(match.group(0))
        return f"\x00MASK_PLACEHOLDER_{len(protected) - 1}\x00"

    result = _PLACEHOLDER_RE.sub(protect, text)
    result = _EMAIL_RE.sub("[EMAIL]", result)
    def mask_phone(match: re.Match[str]) -> str:
        digit_count = sum(character.isdigit() for character in match.group(0))
        return "[PHONE]" if 10 <= digit_count <= 15 else match.group(0)

    result = _PHONE_RE.sub(mask_phone, result)

    names = _configured_names() if approved_names is None else tuple(approved_names)
    valid_names = sorted(
        {name.strip() for name in names if isinstance(name, str) and name.strip()},
        key=len,
        reverse=True,
    )
    for name in valid_names:
        pattern = rf"(?<!\w){re.escape(name)}(?!\w)"
        result = re.sub(pattern, "[PERSON]", result, flags=re.IGNORECASE)

    for index, placeholder in enumerate(protected):
        result = result.replace(f"\x00MASK_PLACEHOLDER_{index}\x00", placeholder)
    return result


def contains_blocked_sensitive_data(text: str) -> bool:
    """Return whether supported high-risk bank/credential patterns are found.

    This flags credential assignments and explicitly labeled account fields
    with 9–18 digit values. Labeled non-bank references can false-positive;
    bare numeric account values and unusual formats can be missed. This is a
    screening signal, not a sanitizer or a guarantee that input is safe. A
    positive result should block external transmission. Unknown or uncertain
    financial data and secret formats require exclusion or manual review.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    return bool(_CREDENTIAL_RE.search(text) or _ACCOUNT_RE.search(text))
