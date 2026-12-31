from extract_metadata import (
    normalize_contract_date,
    extract_date_candidates,
    extract_governing_law_candidates,
    extract_party_candidates,
    resolve_candidates
)


def test_dates():

    assert normalize_contract_date(
        "21st day of January 2003"
    )[0] == "2003-01-21"

    assert normalize_contract_date(
        "15t h day of January 2018"
    )[0] == "2018-01-15"

    assert normalize_contract_date(
        "31 October 2019"
    )[0] == "2019-10-31"

    assert normalize_contract_date(
        "7/1/98"
    )[0] is None


def test_date_extraction():

    text = (
        "This Agreement is made on January 21, 2003."
    )

    result = resolve_candidates(
        extract_date_candidates(text)
    )

    assert result["value"] == "2003-01-21"


def test_governing_law():

    text = (
        "Alpha Inc., a Delaware corporation. "
        "This Agreement shall be governed "
        "by the laws of California."
    )

    result = resolve_candidates(
        extract_governing_law_candidates(text)
    )

    assert result["value"] == "California"


def test_party_extraction():

    text = (
        "This Agreement is made by and between "
        "Alpha LLC and Beta Corporation."
    )

    result = resolve_candidates(
        extract_party_candidates(text)
    )

    assert result["value"] == [
        "Alpha LLC",
        "Beta Corporation"
    ]


def test_multiple_governing_laws():

    text = (
        "This Agreement is governed by the laws of California. "
        "This Agreement is governed by the laws of New York."
    )

    result = resolve_candidates(
        extract_governing_law_candidates(text)
    )

    assert result["status"] == "review_required"

    assert result["value"] is None


def test_missing_metadata():

    result = resolve_candidates([])

    assert result["status"] == "not_found"

def test_alternative_governing_law_formats():

    examples = [

        (
            "The laws of the Federal Republic of Germany "
            "shall apply to the Agreement.",
            "Germany"
        ),

        (
            "This agreement shall be governed by and "
            "construed in accordance with Ohio law.",
            "Ohio"
        ),

        (
            "This Agreement is governed by the laws and "
            "judicial decisions of the State of Florida.",
            "Florida"
        ),

        (
            "The laws of the State of New York "
            "(without giving effect to conflicts of law "
            "principles) govern all matters.",
            "New York"
        ),

        (
            "This Agreement shall be governed in all "
            "respects by the laws of the United States "
            "and the State of Florida.",
            "United States and Florida"
        ),

        (
            "This Agreement is made in accordance with "
            "the laws of the State of Colorado.",
            "Colorado"
        )
    ]

    for text, expected in examples:

        result = resolve_candidates(
            extract_governing_law_candidates(text)
        )

        assert result["value"] == expected, result

def test_law_false_positives():

    examples = [

        "ABC Inc., a Delaware corporation.",

        "The parties submit to the jurisdiction "
        "of the courts of California.",

        "The company is incorporated under "
        "the laws of Delaware."
    ]

    for text in examples:

        result = extract_governing_law_candidates(text)

        assert result == []

def test_additional_date_formats():

    examples = [

        ("31.01.2018", "2018-01-31"),

        ("31/01/2018", "2018-01-31"),

        ("12/31/2018", "2018-12-31"),

        ("20t h day of January, 2020", "2020-01-20"),

        ("1.4.2011", None),

        ("7/1/98", None),

        ("31/02/2018", None)

    ]

    for raw, expected in examples:

        result, status = normalize_contract_date(raw)

        assert result == expected, (raw, result, status)

def test_date_roles():

    text = (
        'This Agreement is made this 1st day of August, '
        '2013 (the "Effective Date").'
    )

    candidates = extract_date_candidates(text)

    roles = {
        candidate["date_role"]
        for candidate in candidates
    }

    assert roles == {
        "agreement_date",
        "effective_date"
    }

    assert all(
        candidate["value"] == "2013-08-01"
        for candidate in candidates
    )

def test_unrelated_dates():

    text = (
        "This Agreement is made on January 21, 2003. "
        "The Agreement shall expire on December 31, 2005."
    )

    candidates = extract_date_candidates(text)

    values = {
        candidate["value"]
        for candidate in candidates
    }

    assert values == {"2003-01-21"}

def test_incomplete_date():

    text = (
        "This Agreement is entered as of this "
        "___ day of _________, 2004."
    )

    assert extract_date_candidates(text) == []

def test_spaced_between():

    text = (
        "B E T W E E N:\n"
        "Alpha Ltd.\n"
        "- and -\n"
        "Beta Corporation"
    )

    result = resolve_candidates(
        extract_party_candidates(text)
    )

    assert result["value"] == [
        "Alpha Ltd.",
        "Beta Corporation"
    ]

def test_labelled_parties():

    text = (
        "Party A (Shipper): Alpha Co., Ltd.\n"
        "Party B (Carrier): Beta Logistics Ltd."
    )

    result = resolve_candidates(
        extract_party_candidates(text)
    )

    assert result["value"] == [

        "Alpha Co., Ltd.",

        "Beta Logistics Ltd."
    ]

def test_separate_company_field():

    text = (
        "This Agreement is made by and between Alpha LLC "
        "(Reseller) and the company set forth below "
        "(Company):\n"
        "Company: Beta Solutions, Inc."
    )

    result = resolve_candidates(
        extract_party_candidates(text)
    )

    assert result["value"] == [

        "Alpha LLC",

        "Beta Solutions, Inc."
    ]

def test_heading_parties():

    text = (
        "RESELLER AGREEMENT\n"
        "BY AND BETWEEN\n\n"
        "ALPHA CORPORATION\n\n"
        "AND\n\n"
        "BETA TECHNOLOGIES\n"
    )

    result = resolve_candidates(
        extract_party_candidates(text)
    )

    assert result["value"] == [

        "ALPHA CORPORATION",

        "BETA TECHNOLOGIES"
    ]



if __name__ == "__main__":

    test_dates()
    test_date_extraction()
    test_governing_law()
    test_party_extraction()
    test_multiple_governing_laws()
    test_missing_metadata()
    test_spaced_between()
    test_labelled_parties()
    test_separate_company_field()
    test_heading_parties()

    print("All basic metadata extraction tests passed.")