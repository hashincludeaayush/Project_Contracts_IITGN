from profiling import detect_encoding, decode_text


def test_encoding():

    samples = [
        ("ASCII", b"Legal Agreement"),

        ("UTF-8", "Party’s obligation".encode("utf-8")),

        ("UTF-8 BOM", "Agreement".encode("utf-8-sig")),

        ("UTF-16", "Agreement".encode("utf-16")),

        ("UTF-32", "Agreement".encode("utf-32")),

        ("CP1252", "Party’s obligation".encode("cp1252")),

        ("Empty", b"")
    ]

    for label, raw_bytes in samples:

        encoding, method = detect_encoding(raw_bytes)

        text, status = decode_text(
            raw_bytes,
            encoding
        )

        print({
            "sample": label,
            "encoding": encoding,
            "method": method,
            "status": status,
            "text": text
        })


if __name__ == "__main__":
    test_encoding()