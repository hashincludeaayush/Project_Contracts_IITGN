import csv
import hashlib
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest


SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))

from ledger_cleaner import (  # noqa: E402
    OUTPUT_COLUMNS,
    SOURCE_COLUMNS,
    export_normalized_csv,
    financial_year_status,
    normalize_agreement_reference,
    normalize_amount,
    normalize_direction,
    normalize_ledger_record,
    normalize_ledger_records,
    normalize_narration_whitespace,
    normalize_posting_date,
    run_pipeline,
    validate_normalized_records,
)
from ledger_profiling import load_register_id_counts  # noqa: E402


def _record(**overrides):
    record = {column: "" for column in SOURCE_COLUMNS}
    record.update({
        "TXN_ID": "SYNTH-TXN-01",
        "POSTING_DATE": "2025-04-15",
        "AGR_REF": "AGR1234",
        "PARTY": "  Example   Organization ",
        "NARRATION": "  test, claim;\n  second line  ",
        "AMOUNT": "1,250.50",
        "CURRENCY": "inr",
        "DR_CR": "DR",
        "BENEFICIARY_ACCOUNT": "000012345678",
        "BANK_CODE": "TEST0ABCDE12",
        "PAYMENT_REF": "SYNTH-REF-001",
        "ENTERED_BY": "Synthetic Person",
        "_source_row_number": 2,
    })
    record.update(overrides)
    return record


def test_supported_dates_and_day_first_ambiguity():
    assert normalize_posting_date("2025-04-01") == (
        "2025-04-01",
        "normalized_iso",
    )
    assert normalize_posting_date("04/05/2025") == (
        "2025-05-04",
        "normalized_day_first_ambiguous",
    )
    assert normalize_posting_date("19/05/2025") == (
        "2025-05-19",
        "normalized_day_first_unambiguous",
    )
    assert normalize_posting_date("15-Apr-2025") == (
        "2025-04-15",
        "normalized_textual_month",
    )
    assert normalize_posting_date("31/02/2025") == ("", "invalid_date")
    assert normalize_posting_date("") == ("", "missing_date")
    assert financial_year_status("2025-04-01") == "within_fy_2025_26"
    assert financial_year_status("2026-04-01") == "outside_fy_2025_26"


def test_amounts_are_exact_and_direction_is_applied_once():
    lakh_amount, lakh_status, lakh_decimal = normalize_amount(
        "Rs 5.25 lakh",
        "DR"
    )
    assert lakh_amount == "525000"
    assert lakh_status == "explicit_lakhs"
    assert lakh_decimal == Decimal("525000")

    already_normalized, status, _ = normalize_amount("525000", "DR")
    assert already_normalized == "525000"
    assert status == "normalized"
    assert normalize_amount("310.00", "DR")[:2] == (
        "310",
        "normalized",
    )
    assert normalize_amount("1 2", "DR") == ("", "invalid_format", None)

    amount, status, magnitude = normalize_amount("(125.50)", "CR")
    assert amount == "125.5"
    assert status == "parenthesized"
    assert magnitude == Decimal("125.50")
    assert normalize_direction("credit") == "CR"

    amount, status, magnitude = normalize_amount("-125", "DR")
    assert amount == "125"
    assert status == "normalized;direction_conflict"
    normalized = normalize_ledger_record(
        _record(AMOUNT="(125.50)", DR_CR="CR"),
        "finance/ledger.csv",
        "a" * 64,
        {"AGR-1234": 1},
    )
    assert normalized["AMOUNT_NORMALIZED"] == "125.5"
    assert normalized["NET_DEBIT_AMOUNT"] == "-125.5"
    assert "direction_conflict" not in normalized["AMOUNT_STATUS"]

    assert normalize_amount("invalid", "DR") == (
        "",
        "invalid_format",
        None,
    )
    assert normalize_amount("", "DR") == ("", "missing_amount", None)


def test_agreement_references_are_conservative_and_register_aware():
    register_ids = {"AGR-1234": 1, "AGR-5555": 2}
    assert normalize_agreement_reference("AGR1234", register_ids) == (
        "AGR-1234",
        "unique_register_match",
    )
    assert normalize_agreement_reference(" agr 1234 ", register_ids) == (
        "AGR-1234",
        "unique_register_match",
    )
    assert normalize_agreement_reference("AGR-5555 ", register_ids) == (
        "AGR-5555",
        "duplicate_register_id_ambiguity",
    )
    assert normalize_agreement_reference("AGR-9999", register_ids) == (
        "AGR-9999",
        "unknown_reference",
    )
    assert normalize_agreement_reference("", register_ids) == (
        "",
        "missing_reference",
    )
    assert normalize_agreement_reference("Example Corp", register_ids) == (
        "",
        "invalid_format",
    )


def test_whitespace_and_sensitive_category_flags_do_not_remove_content():
    normalized = normalize_ledger_record(
        _record(
            PARTY="  Example\t Organization ",
            NARRATION="  UTR SYNTH-REF-02, account 000012345678;\n  preserve claim! ",
        ),
        "finance/ledger.csv",
        "b" * 64,
        {"AGR-1234": 1},
    )
    assert normalized["PARTY_NORMALIZED"] == "Example Organization"
    assert normalized["NARRATION_NORMALIZED"] == (
        "UTR SYNTH-REF-02, account 000012345678;\npreserve claim!"
    )
    categories = json.loads(normalized["SENSITIVE_DATA_TYPES"])
    assert {
        "beneficiary_account",
        "bank_code",
        "payment_reference",
        "personnel",
        "narration_account_number",
        "narration_payment_reference",
    }.issubset(categories)
    assert "000012345678" not in normalized["SENSITIVE_DATA_TYPES"]
    assert normalized["BENEFICIARY_ACCOUNT"] == "000012345678"
    assert normalize_narration_whitespace(
        " first line \r\n\r\n second line "
    ) == "first line\n\nsecond line"


def test_export_round_trip_preserves_csv_content_leading_zeroes_and_repeatability(
    tmp_path
):
    source = _record(
        PARTY='Example, "Quoted" Party',
        NARRATION="First line\nSecond line, with punctuation.",
        BENEFICIARY_ACCOUNT="000000000123",
    )
    normalized = normalize_ledger_record(
        source,
        "finance/ledger.csv",
        "c" * 64,
        {"AGR-1234": 1},
    )
    first_path = export_normalized_csv(
        [normalized],
        tmp_path / "first.csv"
    )
    second_path = export_normalized_csv(
        [normalized],
        tmp_path / "second.csv"
    )
    assert hashlib.sha256(first_path.read_bytes()).digest() == hashlib.sha256(
        second_path.read_bytes()
    ).digest()

    with first_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = list(reader)
    assert reader.fieldnames == OUTPUT_COLUMNS
    assert len(rows) == 1
    assert rows[0]["PARTY"] == source["PARTY"]
    assert rows[0]["NARRATION"] == source["NARRATION"]
    assert rows[0]["BENEFICIARY_ACCOUNT"] == "000000000123"
    assert rows[0]["NARRATION_NORMALIZED"] == (
        "First line\nSecond line, with punctuation."
    )


def test_recomputation_rejects_changed_source_and_derived_values():
    source = _record()
    source_rows = [source]
    normalized_rows = normalize_ledger_records(
        source_rows,
        "finance/ledger.csv",
        "d" * 64,
        {"AGR-1234": 1},
    )
    assert validate_normalized_records(
        source_rows,
        normalized_rows,
        "finance/ledger.csv",
        "d" * 64,
        {"AGR-1234": 1},
    )

    altered = [dict(normalized_rows[0])]
    altered[0]["AMOUNT_NORMALIZED"] = "999"
    with pytest.raises(ValueError, match="recomputation"):
        validate_normalized_records(
            source_rows,
            altered,
            "finance/ledger.csv",
            "d" * 64,
            {"AGR-1234": 1},
        )

    altered = [dict(normalized_rows[0])]
    altered[0]["PARTY"] = "Changed source"
    with pytest.raises(ValueError, match="Original field changed"):
        validate_normalized_records(
            source_rows,
            altered,
            "finance/ledger.csv",
            "d" * 64,
            {"AGR-1234": 1},
        )


def test_full_source_pipeline_preserves_records_and_is_repeatable(tmp_path):
    register_path = SRC.parent / "data" / "clean" / "register" / "normalized_register.csv"
    first_path = tmp_path / "normalized-first.csv"
    second_path = tmp_path / "normalized-second.csv"
    source, first_rows, _ = run_pipeline(
        register_path=register_path,
        output_path=first_path
    )
    _, second_rows, _ = run_pipeline(
        register_path=register_path,
        output_path=second_path
    )

    assert len(source["records"]) == len(first_rows) == 309
    assert first_rows == second_rows
    assert hashlib.sha256(first_path.read_bytes()).digest() == hashlib.sha256(
        second_path.read_bytes()
    ).digest()
    for source_row, output_row in zip(source["records"], first_rows):
        for column in SOURCE_COLUMNS:
            assert output_row[column] == source_row[column]
    assert len({row["TXN_ID"] for row in first_rows}) == 309
    assert Counter(row["POSTING_DATE_STATUS"] for row in first_rows) == {
        "normalized_iso": 189,
        "normalized_day_first_unambiguous": 39,
        "normalized_day_first_ambiguous": 26,
        "normalized_textual_month": 55,
    }
    assert Counter(row["FY_VALIDATION_STATUS"] for row in first_rows) == {
        "within_fy_2025_26": 309
    }
    assert Counter(row["REFERENCE_STATUS"] for row in first_rows) == {
        "unique_register_match": 296,
        "duplicate_register_id_ambiguity": 5,
        "unknown_reference": 4,
        "missing_reference": 4,
    }
    assert Counter(row["CURRENCY_NORMALIZED"] for row in first_rows) == {
        "INR": 303,
        "USD": 6,
    }
    assert Counter(row["DR_CR_NORMALIZED"] for row in first_rows) == {
        "DR": 305,
        "CR": 4,
    }
    with first_path.open("r", encoding="utf-8-sig", newline="") as file:
        round_trip = list(csv.DictReader(file))
    assert len(round_trip) == 309
    assert round_trip == first_rows
