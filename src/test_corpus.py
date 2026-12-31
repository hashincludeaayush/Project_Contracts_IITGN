import hashlib

import json

from build_corpus import build_corpus, build_clean_corpus
from ingest import ingest, HANDOVER
from profiling import profile_files
from filter import (
    load_review_decisions,
    validate_review_decisions,
)
from build_corpus import rename_with_retry
from pathlib import Path
import pytest

def test_rename_retry(monkeypatch, tmp_path):

    source = tmp_path / "temporary"

    destination = tmp_path / "published"

    source.mkdir()

    (source / "contract.txt").write_text(
        "Agreement text",
        encoding="utf-8"
    )

    original_rename = Path.rename

    calls = {"count": 0}

    def simulated_rename(self, target):

        calls["count"] += 1

        if calls["count"] == 1:

            error = PermissionError(
                "Simulated temporary Windows lock"
            )

            error.winerror = 5

            raise error

        return original_rename(self, target)

    monkeypatch.setattr(
        Path,
        "rename",
        simulated_rename
    )

    rename_with_retry(

        source,

        destination,

        initial_delay=0

    )

    assert calls["count"] == 2

    assert destination.exists()

    assert not source.exists()

    assert (

        destination / "contract.txt"

    ).read_text(
        encoding="utf-8"
    ) == "Agreement text"

def test_rename_existing_destination(tmp_path):

    source = tmp_path / "temporary"

    destination = tmp_path / "published"

    source.mkdir()

    destination.mkdir()

    with pytest.raises(FileExistsError):

        rename_with_retry(

            source,

            destination
        )

    assert source.exists()

    assert destination.exists()

def test_rename_persistent_failure(monkeypatch, tmp_path):

    source = tmp_path / "temporary"

    destination = tmp_path / "published"

    source.mkdir()

    calls = {"count": 0}

    def failed_rename(self, target):

        calls["count"] += 1

        error = PermissionError(
            "Persistent Windows lock"
        )

        error.winerror = 5

        raise error

    monkeypatch.setattr(
        Path,
        "rename",
        failed_rename
    )

    with pytest.raises(PermissionError):

        rename_with_retry(

            source,

            destination,

            attempts=3,

            initial_delay=0
        )

    assert calls["count"] == 3

    assert source.exists()

    assert not destination.exists()

def test_corpus_build_and_repeatability():

    profiles = profile_files(ingest(HANDOVER))
    reviews = load_review_decisions(
        HANDOVER.parents[1] / "config" / "document_reviews.json"
    )

    assert validate_review_decisions(
        profiles,
        reviews
    ) == []

    doc_4857 = [
        profile
        for profile in profiles
        if profile["filename"] == "doc_4857.txt"
    ][0]

    assert doc_4857["sha256"] == (
        "ec2b3597a1a1c6c029d55e664649b3c2631"
        "b873c027176f14c83cfd3e99cbbce"
    )

    first = build_corpus()
    first_manifest = first["manifest"]
    first_hashes = {
        item["filename"]: item["output_sha256"]
        for item in first_manifest["documents"]
    }

    second = build_corpus()
    second_hashes = {
        item["filename"]: item["output_sha256"]
        for item in second["manifest"]["documents"]
    }

    assert first_hashes == second_hashes

    assert len(first_hashes) == first["documents"]
    assert len(set(first_hashes)) == first["documents"]

    clean = build_clean_corpus(
        first["staging_dir"],
        first["clean_dir"]
    )

    clean_hashes = {
        item["filename"]: item["clean_sha256"]
        for item in clean["manifest"]["documents"]
    }

    assert len(clean_hashes) == clean["documents"]
    assert len(set(clean_hashes)) == clean["documents"]

    clean_again = build_clean_corpus(
        first["staging_dir"],
        first["clean_dir"]
    )

    clean_again_hashes = {
        item["filename"]: item["clean_sha256"]
        for item in clean_again["manifest"]["documents"]
    }

    assert clean_hashes == clean_again_hashes

    print("Corpus repeatability test passed.")


if __name__ == "__main__":
    test_corpus_build_and_repeatability()
