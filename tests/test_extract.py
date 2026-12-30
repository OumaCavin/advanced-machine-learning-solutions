"""Tests for the extraction layer."""

from __future__ import annotations

from pathlib import Path

from pipeline.extract import (
    count_question_marks,
    extract_answers,
    extract_questions_from_docx,
    read_docx_blocks,
)

EXPECTED_QUESTION_MARKS = 530
EXPECTED_QUESTION_COUNT = 508
EXPECTED_ANSWER_COUNT = 484


def test_literal_question_mark_count(source_docx: Path) -> None:
    """The literal count of question marks in the source document."""

    total, in_paragraphs, in_tables = count_question_marks(source_docx)
    assert total == EXPECTED_QUESTION_MARKS
    assert in_paragraphs == EXPECTED_QUESTION_MARKS
    assert in_tables == 0
    assert in_paragraphs + in_tables == total


def test_question_extraction(source_docx: Path) -> None:
    """Every extracted question ends with a question mark and is unique in order."""

    questions = extract_questions_from_docx(source_docx)
    assert len(questions) == EXPECTED_QUESTION_COUNT
    assert all(question.endswith("?") for question in questions)
    assert all(len(question.strip("? 	")) >= 3 for question in questions)
    # The first question is the opening item of the assignment.
    assert questions[0].startswith("How do supervised, unsupervised")


def test_answers_are_parsed(answers_markdown: Path) -> None:
    """The answers document splits into question and body pairs."""

    answers = extract_answers(answers_markdown)
    assert len(answers) == EXPECTED_ANSWER_COUNT
    assert all(answer.question.endswith("?") for answer in answers)
    assert all(answer.word_count >= 0 for answer in answers)
    assert all(answer.word_count > 0 for answer in answers if answer.body.strip())
    # Answer identifiers are sequential and start at one.
    assert [answer.index for answer in answers] == list(range(1, EXPECTED_ANSWER_COUNT + 1))


def test_unanswered_headings_are_detected(answers_markdown: Path) -> None:
    """Question headings that carry no answer text are reported, not hidden.

    The source document poses a number of questions that are never followed by
    an answer. This is a property of the source, not a parsing fault, so the
    count is pinned by a test to make sure a regression in the extractor is
    caught.
    """

    answers = extract_answers(answers_markdown)
    unanswered = [answer for answer in answers if not answer.body.strip()]
    assert len(unanswered) == 29
    assert all(answer.question.endswith("?") for answer in unanswered)
    assert all(answer.word_count == 0 for answer in unanswered)


def test_answer_bodies_do_not_leak_into_the_next_question(answers_markdown: Path) -> None:
    """Each answer body stops before the next question heading."""

    answers = extract_answers(answers_markdown)
    for answer in answers[:50]:
        assert "**" + answer.question + "**" not in answer.body


def test_document_blocks_are_readable(source_docx: Path) -> None:
    """Paragraphs and table cells are both extracted."""

    paragraphs, cells = read_docx_blocks(source_docx)
    assert len(paragraphs) == 3309
    assert len(cells) > 0
    assert any("?" in text for text in paragraphs)
