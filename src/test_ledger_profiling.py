import csv
import hashlib
import sys
from pathlib import Path

import pytest


SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))

from ledger_profiling import (  # noqa: E402
    HANDOVER,
    SOURCE_COLUMNS,
    decode_ledger_file,
    detect_ledger_delimiter,
    extract_ledger_file,
    load_register_id_counts,
    parse_ledger_csv,
    print_profile_summary,
    profile_ledger_source,
)
from profiling import decode_text  # noqa: E402


@pytest.fixture(scope="module")
def ledger_profile():
    return profile_ledger_source(
        register_id_counts=load_register_id_counts()
    )


def test_extracts_and_strictly_decodes_original_finance_csv(ledger_profile):
    source = extract_ledger_file(HANDOVER)
    assert source["filename"] == "ledger_extract_FY2025-26.csv"
    assert "finance" in source["source_path"].casefold()
    assert ledger_profile["encoding"] == "ascii"
    assert ledger_profile["decode_status"] == "success"
    assert ledger_profile["sha256"] == hashlib.sha256(
        source["raw_bytes"]
    ).hexdigest()

    text, status = decode_text(b"safe ascii text", "ascii")
    assert (text, status) == ("safe ascii text", "success")
    failed_text, failed_status = decode_text(b"\xff", "ascii")
    assert failed_text is None
    assert failed_status == "decode_failed"
    assert decode_ledger_file({"raw_bytes": b"plain utf-8: \xc3\xa9"})[
        "decode_status"
    ] == "success"


def test_profiles_verified_source_observations(ledger_profile):
    assert ledger_profile["header"] == SOURCE_COLUMNS
    assert ledger_profile["delimiter"] == ","
    assert ledger_profile["malformed_rows"] == []

    profile = ledger_profile["profile"]
    assert profile["record_count"] == 309
    assert profile["exact_duplicate_count"] == 0
    assert profile["duplicate_transaction_ids"] == 0
    assert profile["missing_values"]["AGR_REF"] == 4
    assert profile["missing_values"]["PARTY"] == 4
    assert profile["date_formats"] == {
        "iso": 189,
        "slash": 65,
        "textual_month": 55,
    }
    assert profile["fy_2025_26_valid_count"] == 309
    assert profile["amount_formats"] == {
        "plain_decimal": 191,
        "integer": 36,
        "lakh": 34,
        "comma_grouped": 44,
        "parenthesized": 4,
    }
    assert profile["currency_counts"] == {"INR": 303, "USD": 6}
    assert profile["direction_counts"] == {"DR": 305, "CR": 4}
    assert profile["agreement_reference_statuses"] == {
        "unique_register_match": 296,
        "duplicate_register_id_ambiguity": 5,
        "unknown_reference": 4,
        "missing_reference": 4,
    }


def test_rejects_schema_mismatch_and_tracks_malformed_row_count():
    with pytest.raises(ValueError, match="header"):
        detect_ledger_delimiter("wrong,header\n")
    valid_header = ",".join(SOURCE_COLUMNS)
    parsed = parse_ledger_csv(
        valid_header + "\n" + ",".join(["x"] * (len(SOURCE_COLUMNS) - 1))
    )
    assert parsed["records"] == []
    assert parsed["malformed_rows"] == [2]


def test_profile_summary_contains_aggregate_counts_only(
    ledger_profile,
    capsys
):
    print_profile_summary(ledger_profile)
    output = capsys.readouterr().out
    protected_values = [
        row[column]
        for row in ledger_profile["records"][:3]
        for column in ("BENEFICIARY_ACCOUNT", "BANK_CODE", "PAYMENT_REF", "ENTERED_BY")
        if row[column]
    ]
    assert "record_count: 309" in output
    assert "sensitive_column_nonempty_counts" in output
    assert not any(value in output for value in protected_values)
