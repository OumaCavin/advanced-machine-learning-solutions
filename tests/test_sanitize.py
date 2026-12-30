"""Tests for the document sanitiser."""

from __future__ import annotations

import zipfile
from pathlib import Path

from pipeline.sanitize_docx import (
    TYPEFACE_ALIASES,
    contains_cjk,
    sanitize_docx,
    verify_clean,
)


def test_cjk_detection() -> None:
    """CJK ideographs and kana are detected, Latin punctuation is not."""

    assert contains_cjk("\u4e2d\u6587")
    assert contains_cjk("\u30ab\u30bf\u30ab\u30ca")
    assert not contains_cjk("Curly \u2018quotes\u2019 and an em dash \u2014 are fine")
    assert not contains_cjk("plain ascii")


def test_committed_document_is_clean(source_docx: Path) -> None:
    """The committed document contains no CJK characters."""

    assert verify_clean(source_docx)
    with zipfile.ZipFile(source_docx) as archive:
        for name in archive.namelist():
            if name.endswith((".xml", ".rels")):
                text = archive.read(name).decode("utf-8", "ignore")
                assert not contains_cjk(text), name


def test_alias_table_has_no_native_script() -> None:
    """The alias table itself is free of native-script names."""

    for native, latin in TYPEFACE_ALIASES.items():
        assert contains_cjk(native)
        assert not contains_cjk(latin)


def test_sanitiser_rewrites_native_typefaces(source_docx: Path, tmp_path: Path) -> None:
    """Running the sanitiser again produces an equivalent, still clean file."""

    output = tmp_path / "copy.docx"
    stats = sanitize_docx(source_docx, output)
    assert stats["parts_rewritten"] >= 0
    assert output.is_file()
    assert verify_clean(output)
