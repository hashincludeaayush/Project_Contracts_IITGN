from ingest import ingest, HANDOVER

from profiling import (
    profile_files,
    inspect_document_profile
)


def main():

    files = ingest(HANDOVER)

    profiles = profile_files(files)

    while True:

        filename = input(
            "\nEnter filename (or exit): "
        ).strip()

        if filename.lower() == "exit":
            break

        inspect_document_profile(
            profiles,
            filename
        )


if __name__ == "__main__":
    main()