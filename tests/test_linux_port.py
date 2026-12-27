"""Linux-specific limits: file names are capped in bytes, not characters."""
from __future__ import annotations

import pytest

from src.core.file_naming import (
    MAX_NAME_BYTES, final_output_dir, sanitize_file_name, sanitize_folder_name, utf8_len,
)
from src.downloader.mega_folder import _dedup_paths, _suffixed_folder_name

LONG_NAMES = ["ф" * 300, "漢" * 300, "😀" * 300, "a" * 300]


@pytest.mark.parametrize("stem", LONG_NAMES)
def test_long_names_can_be_created_with_their_sidecar(tmp_path, stem):
    name = sanitize_file_name(stem + ".mkv")
    assert name.endswith(".mkv")
    assert sanitize_file_name(name) == name
    folder = final_output_dir(stem, 123456, tmp_path)
    folder.mkdir()
    (folder / (name + ".part.progress.json")).write_text("{}")


@pytest.mark.parametrize("stem", LONG_NAMES)
def test_collision_suffix_survives_the_byte_limit(stem):
    name = sanitize_file_name(stem + ".mkv")
    first, second = _dedup_paths([(name,), (name,)])
    assert first != second
    assert second[0].endswith(" (2).mkv") or second[0].endswith(" (1).mkv")
    assert sanitize_file_name(second[0]) == second[0]

    folder = sanitize_folder_name(stem, 80)
    assert _suffixed_folder_name(folder, 2).endswith(" (2)")


def test_huge_extension_is_still_bounded():
    assert utf8_len(sanitize_file_name("a." + "漢" * 300)) <= MAX_NAME_BYTES
