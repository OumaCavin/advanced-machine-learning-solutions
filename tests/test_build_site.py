"""Tests for the site payload builder."""

from __future__ import annotations

import json
from pathlib import Path

from pipeline.build_site import build_payload, markdown_to_html, write_payload
from pipeline.extract import extract_source


def test_markdown_rendering_escapes_and_emphasises() -> None:
    """Markdown emphasis becomes HTML and raw angle brackets are escaped."""

    html = markdown_to_html("A **bold** claim with <script> in it.")
    assert "<strong>bold</strong>" in html
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_payload_structure(source_docx: Path, answers_markdown: Path) -> None:
    """The payload carries the statistics, inventory, answers and the report."""

    extraction = extract_source(source_docx, answers_markdown)
    payload = build_payload(extraction)

    stats = payload.analysis["stats"]
    assert stats["questionMarkCount"] == 530
    assert stats["questionCount"] == 508
    assert stats["answerCount"] == 484
    assert stats["uniqueCount"] + stats["duplicateCount"] + stats["nearDuplicateCount"] == 508
    assert stats["answeredCount"] == 455
    assert stats["unansweredCount"] == 29

    assert len(payload.questions) == 508
    assert len(payload.answers) == 484
    assert payload.report.startswith("# Question Analysis and Duplicate Audit")
    assert len(payload.analysis["unansweredQuestions"]) == 29


def test_question_records_are_complete(source_docx: Path, answers_markdown: Path) -> None:
    """Every inventory row carries a classification, a theme and a decision."""

    extraction = extract_source(source_docx, answers_markdown)
    payload = build_payload(extraction)
    for question in payload.questions:
        assert question["classification"] in {"unique", "duplicate", "near-duplicate"}
        assert question["recommendation"] in {"retain", "merge", "consolidate"}
        assert question["theme"]
        assert question["text"].endswith("?")
        assert question["rationale"]


def test_answers_are_linked(source_docx: Path, answers_markdown: Path) -> None:
    """Most questions carry a link to a written answer."""

    extraction = extract_source(source_docx, answers_markdown)
    payload = build_payload(extraction)
    linked = [q for q in payload.questions if q["answerId"] is not None]
    assert len(linked) >= 480


def test_payload_is_deterministic(source_docx: Path, answers_markdown: Path, tmp_path: Path) -> None:
    """Running the builder twice produces byte identical output."""

    extraction = extract_source(source_docx, answers_markdown)
    first = tmp_path / "first"
    second = tmp_path / "second"
    write_payload(build_payload(extraction), first, first / "report.md")
    write_payload(build_payload(extraction), second, second / "report.md")
    for name in ("analysis.json", "questions.json", "answers.json"):
        assert (first / name).read_text() == (second / name).read_text()
    assert (first / "report.md").read_text() == (second / "report.md").read_text()


def test_committed_payload_matches_a_fresh_build(
    source_docx: Path, answers_markdown: Path, project_root: Path
) -> None:
    """The committed JSON payload is in sync with the pipeline."""

    extraction = extract_source(source_docx, answers_markdown)
    payload = build_payload(extraction)
    committed = json.loads(
        (project_root / "app" / "data" / "analysis.json").read_text(encoding="utf-8")
    )
    assert committed["stats"] == payload.analysis["stats"]
