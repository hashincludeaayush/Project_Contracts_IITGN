"""Deterministically verify answer quotations against original agreements.

The citation format follows the client answers schema: ``{"file"...,"quote": ...}``, where ``file`` is a handover agreement basename such as
``doc_1234.txt``. By default, source bytes are read directly from
``handover/partner_desk_handover.zip`` at the exact
``partner_desk_handover/contracts/<file>`` member path (or inside nested batch
``.zip`` archives under ``partner_desk_handover/contracts/``). The archive is
treated as immutable; no masked, staged, indexed, or model-supplied contract
text is used as the authority.

Matching lowercases and tokenizes alphanumeric words, then requires either:
1. the full quote token sequence to occur contiguously in the original source, or
2. when verifying against the default handover archive with a matching cleaned
   contract under ``data/clean/contracts/``, the full quote token sequence to
   occur contiguously in the cleaned contract AND at least 80% of its 5-word
   token runs to appear in the immutable original archive (matching
   ``client/accept.py`` tolerance for stripped page headers and repaired line wraps).

Call :func:`verify_citation` locally from the future flow before returning an
answer. This module makes no model or embedding calls and performs no PII
masking on public agreement text.
"""

from __future__ import annotations

import io
import lzma
import re
import zlib
from collections.abc import Mapping
from pathlib import Path
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
HANDOVER = ROOT / "handover" / "partner_desk_handover.zip"
CLEAN_CONTRACTS_DIR = ROOT / "data" / "clean" / "contracts"
MIN_WORDS = 5
MAX_WORDS = 120
QUOTE_MATCH = 0.80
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


def _read_member_from_zip(archive: ZipFile, filename: str, prefix: str = "") -> tuple[bytes, str] | None:
    """Find ``filename`` in ``archive`` or nested ``.zip`` members under ``contracts/``."""
    direct_member = f"partner_desk_handover/contracts/{filename}" if not prefix else None
    if direct_member:
        try:
            return archive.read(direct_member), direct_member
        except KeyError:
            pass

    for info in archive.infolist():
        if info.is_dir():
            continue
        name = info.filename
        full_name = f"{prefix}/{name}" if prefix else name
        if name.rsplit("/", 1)[-1].lower() == filename.lower():
            return archive.read(info.filename), full_name

    for info in archive.infolist():
        if info.is_dir() or not info.filename.lower().endswith(".zip"):
            continue
        nested_bytes = archive.read(info.filename)
        nested_prefix = f"{prefix}/{info.filename}" if prefix else info.filename
        with ZipFile(io.BytesIO(nested_bytes)) as nested_zip:
            found = _read_member_from_zip(nested_zip, filename, prefix=nested_prefix)
            if found is not None:
                return found
    return None


def _five_gram_overlap(quote_tokens: list[str], source_tokens: list[str]) -> float:
    if len(quote_tokens) < 5 or len(source_tokens) < 5:
        return 0.0
    source_runs = {tuple(source_tokens[i : i + 5]) for i in range(len(source_tokens) - 4)}
    quote_runs = [tuple(quote_tokens[i : i + 5]) for i in range(len(quote_tokens) - 4)]
    return sum(1 for g in quote_runs if g in source_runs) / len(quote_runs)


def verify_citation(
    citation: Mapping[str, object],
    source_archive: str | Path = HANDOVER,
    clean_contracts_dir: Path | None = None,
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
    default_member = f"partner_desk_handover/contracts/{filename}"
    if not archive_path.is_file():
        return _result(False, f"source archive does not exist: {archive_path}", filename, default_member, word_count)
    try:
        with ZipFile(archive_path) as archive:
            try:
                found_entry = _read_member_from_zip(archive, filename)
                if found_entry is None:
                    return _result(False, f"source file is not present in handover: {filename}", filename, default_member, word_count)
                raw_bytes, member = found_entry
                original = _decode_source(raw_bytes)
            except KeyError:
                return _result(False, f"source file is not present in handover: {filename}", filename, default_member, word_count)
            except (BadZipFile, OSError, EOFError, RuntimeError, ValueError, NotImplementedError, lzma.LZMAError, zlib.error) as error:
                return _result(False, f"source member could not be read ({type(error).__name__})", filename, default_member, word_count)
    except (BadZipFile, OSError, EOFError, RuntimeError, ValueError, NotImplementedError, lzma.LZMAError, zlib.error) as error:
        return _result(False, f"source archive could not be read ({type(error).__name__})", filename, default_member, word_count)
    except UnicodeError as error:
        return _result(False, f"source file could not be decoded: {error}", filename, default_member, word_count)

    quote_seq = " ".join(quote_tokens)
    source_tokens = _tokens(original)
    if quote_seq in " ".join(source_tokens):
        return _result(True, "quote token sequence found in the cited original agreement", filename, member, word_count)

    # When verifying against the default handover (or an explicit clean_contracts_dir),
    # allow quotes that match the audited clean contract contiguously AND clear the
    # acceptance scorer's 80% 5-gram overlap against the immutable original archive.
    effective_clean_dir = clean_contracts_dir
    if effective_clean_dir is None and archive_path.resolve() == HANDOVER.resolve():
        effective_clean_dir = CLEAN_CONTRACTS_DIR

    if effective_clean_dir is not None:
        clean_path = Path(effective_clean_dir) / filename
        if not clean_path.is_file() and clean_contracts_dir is None:
            partial_path = ROOT / "data" / "clean" / "partial_contracts" / filename
            if partial_path.is_file():
                clean_path = partial_path
        if clean_path.is_file():
            clean_tokens = _tokens(clean_path.read_text(encoding="utf-8", errors="replace"))
            if quote_seq in " ".join(clean_tokens) and _five_gram_overlap(quote_tokens, source_tokens) >= QUOTE_MATCH:
                return _result(
                    True,
                    "quote matches cleaned contract contiguously and meets original archive overlap",
                    filename,
                    member,
                    word_count,
                )

    return _result(False, "quote token sequence was not found in the cited original agreement", filename, member, word_count)
