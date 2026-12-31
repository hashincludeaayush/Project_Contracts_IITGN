"""Deterministically verify answer quotations against original agreements.

The citation format follows the client answers schema: ``{"file"...,"quote": ...}``, where ``file`` is a handover agreement basename such as
``doc_1234.txt``. By default, source bytes are read directly from
``handover/partner_desk_handover.zip`` at the exact
``partner_desk_handover/contracts/<file>`` member path. The archive is treated
as immutable; no cleaned, masked, staged, indexed, or model-supplied contract
text is used as the authority.

Matching lowercases and tokenizes alphanumeric words, then requires the full
quote token sequence to occur contiguously in the source. This allows
punctuation, capitalization, spacing, and line-break differences, but does not
allow words to be inserted, omitted, reordered, or substituted. This is
deliberately stricter than the acceptance scorer's 5-token-run overlap test.
It verifies quotation authenticity only, not whether the quotation supports
the answer's reasoning or whether the answer is factually correct.

Call :func:`verify_citation` locally from the future flow before returning an
answer. This module makes no model or embedding calls and performs no PII
masking on public agreement text.
"""

from __future__ import annotations

import lzma
import re
import zlib
from collections.abc import Mapping
from pathlib import Path
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
HANDOVER = ROOT / "handover" / "partner_desk_handover.zip"
MIN_WORDS = 5
MAX_WORDS = 120
_FILENAME_RE = re.compile(r"doc_[0-9]+\.txt\Z")
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _result(
    verified: bool,
    reason: str,
    filename: str | None = None,
    source_path: str | None = None,
    word_count: int | None = None,
) -> dict[str, object]:
    return {
        "verified": verified,
        "reason": reason,
        "file": filename,
        "source_path": source_path,
        "word_count": word_count,
    }


def _tokens(text: str) -> list[str]:
    # Match client/accept.py::toks exactly: lowercase first, then ASCII tokens.
    return _TOKEN_RE.findall(text.lower())


def _decode_source(raw: bytes) -> str:
    """Decode common source encodings without altering stored source bytes."""
    for encoding in ("utf-8-sig", "utf-16", "utf-32", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding, errors="strict")
        except (UnicodeDecodeError, LookupError):
            continue
    # latin-1 maps every byte, so this is unreachable but keeps the contract
    # explicit should the candidate list ever be changed.
    raise UnicodeError("source file could not be decoded")


def verify_citation(
    citation: Mapping[str, object],
    source_archive: str | Path = HANDOVER,
) -> dict[str, object]:
    """Verify one ``{"file": basename, "quote": text}`` citation.

    Returns a dictionary with ``verified`` (bool), ``reason`` (str), ``file``,
    ``source_path`` (the archive member, when resolved), and ``word_count``.
    Invalid citation shape, unsafe/unknown filenames, missing files, and quote
    length or content mismatches return ``verified=False`` with a reason.
    ``source_archive`` is injectable for isolated tests; production defaults
    to the original handover archive.
    """
    if not isinstance(citation, Mapping):
        return _result(False, "citation must be a mapping with file and quote fields")
    if "file" not in citation:
        return _result(False, "citation is missing the file field")
    if "quote" not in citation:
        return _result(False, "citation is missing the quote field")

    filename = citation["file"]
    quote = citation["quote"]
    if not isinstance(filename, str) or not filename:
        return _result(False, "file must be a non-empty agreement filename")
    if not _FILENAME_RE.fullmatch(filename):
        return _result(False, "file must be a handover agreement basename like doc_1234.txt")
    if not isinstance(quote, str):
        return _result(False, "quote must be a string")

    quote_tokens = _tokens(quote)
    word_count = len(quote_tokens)
    if not MIN_WORDS <= word_count <= MAX_WORDS:
        return _result(
            False,
            f"quote has {word_count} words; allowed range is {MIN_WORDS} to {MAX_WORDS}",
            filename,
            f"partner_desk_handover/contracts/{filename}",
            word_count,
        )

    archive_path = Path(source_archive)
    member = f"partner_desk_handover/contracts/{filename}"
    if not archive_path.is_file():
        return _result(False, f"source archive does not exist: {archive_path}", filename, member, word_count)
    try:
        with ZipFile(archive_path) as archive:
            try:
                original = _decode_source(archive.read(member))
            except KeyError:
                return _result(False, f"source file is not present in handover: {filename}", filename, member, word_count)
            except (BadZipFile, OSError, EOFError, RuntimeError, ValueError, NotImplementedError, lzma.LZMAError, zlib.error) as error:
                return _result(False, f"source member could not be read ({type(error).__name__})", filename, member, word_count)
    except (BadZipFile, OSError, EOFError, RuntimeError, ValueError, NotImplementedError, lzma.LZMAError, zlib.error) as error:
        return _result(False, f"source archive could not be read ({type(error).__name__})", filename, member, word_count)
    except UnicodeError as error:
        return _result(False, f"source file could not be decoded: {error}", filename, member, word_count)

    source_tokens = _tokens(original)
    # One normalized string search avoids allocating and comparing a token
    # slice at every source position (quadratic in the worst case). Spaces
    # delimit tokens, so this is equivalent to exact contiguous token matching.
    found = " ".join(quote_tokens) in " ".join(source_tokens)
    if not found:
        return _result(False, "quote token sequence was not found in the cited original agreement", filename, member, word_count)
    return _result(True, "quote token sequence found in the cited original agreement", filename, member, word_count)
