from pathlib import Path
from zipfile import ZipFile
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
HANDOVER = ROOT / "handover" / "partner_desk_handover.zip"

def read_zip(archive, parent_path=""):

    files = []

    for item in archive.infolist():

        if item.is_dir():
            continue

        source_path = parent_path + item.filename

        raw_bytes = archive.read(item)

        if item.filename.lower().endswith(".zip"):

            with ZipFile(BytesIO(raw_bytes)) as nested_zip:

                nested_files = read_zip(
                    nested_zip,
                    source_path + "/"
                )

                files.extend(nested_files)

        else:

            files.append({
                "filename": Path(item.filename).name,
                "source_path": source_path,
                "size_bytes": len(raw_bytes),
                "raw_bytes": raw_bytes
            })

    return files

def ingest(zip_path):

    with ZipFile(zip_path) as archive:

        files = read_zip(archive)

    return files

def main():

    files = ingest(HANDOVER)

    print(f"Total files discovered: {len(files)}")
    # print(files.items())

    for file in files:
        # print(file.values())
        print(
            file["source_path"],
            file["size_bytes"],
            "bytes"
        )

if __name__ == "__main__":
    main()
