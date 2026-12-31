from text_cleaner import clean_stage_one


def main():

    # Test line endings and page breaks
    result = clean_stage_one(
        "Agreement\r\nPayment\fTermination"
    )

    assert result["cleaned_text"] == (
        "Agreement\nPayment\n\nTermination"
    )

    # Test HTML markup
    result = clean_stage_one(
        "<html><body>"
        "<p>Payment <b>Terms</b></p>"
        "</body></html>"
    )

    assert "Payment Terms" in result["cleaned_text"]

    # Test HTML entities
    result = clean_stage_one(
        "Buyer &amp; Seller"
    )

    assert result["cleaned_text"] == (
        "Buyer & Seller"
    )

    # Test preservation of meaningful angle brackets
    result = clean_stage_one(
        "<Signature page follows.>"
    )

    assert result["cleaned_text"] == (
        "<Signature page follows.>"
    )

    # Test preservation of redactions
    result = clean_stage_one(
        "Price per unit: [***]"
    )

    assert result["cleaned_text"] == (
        "Price per unit: [***]"
    )

    print("All Stage 1 cleaning tests passed.")


if __name__ == "__main__":
    main()