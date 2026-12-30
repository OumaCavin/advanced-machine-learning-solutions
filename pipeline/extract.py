"""Extraction layer for the SDS 6217 question atlas.

Responsibilities
----------------
* Read the source Microsoft Word document that holds the assignment and the
  model-written answers.
* Produce a deterministic, auditable extraction of
  - every question found in the document,
  - the literal count of question-mark characters ("?") in the document,
  - the answer body that follows each question.

Nothing in this module performs classification or presentation logic; that is
kept in :mod:pipeline.classify and :mod:pipeline.build_site so each layer can
be tested in isolation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from docx import Document

__all__ = [
    "Answer",
    "ExtractionResult",
    "extract_answers",
    "extract_questions_from_docx",
    "count_question_marks",
    "read_docx_blocks",
]

# A paragraph is treated as a question when its text ends with a question mark.
_QUESTION_SUFFIX = "?"

# In the answers document each question is rendered as a fully bolded line.
_BOLD_QUESTION = re.compile(r"^\*\*(?P<text>[^*].*?)\*\*$")

# Markdown emphasis markers that carry no meaning for the reader.
_EMPHASIS = re.compile(r"\*\*(.+?)\*\*|\*(.+?)\*|\x60(.+?)\x60")


@dataclass(slots=True)
class Answer:
    """A single question together with the answer that follows it."""

    question: str
    body: str
    index: int = 0
    word_count: int = 0
    sections: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ExtractionResult:
    """Everything the pipeline needs to know about the source document."""

    questions: list[str]
    question_mark_count: int
    paragraph_count: int
    table_count: int
    answers: list[Answer]
    source_path: Path


def _strip_emphasis(text: str) -> str:
    """Remove Markdown emphasis markers while keeping the visible words."""

    def _replace(match: re.Match[str]) -> str:
        return next(group for group in match.groups() if group is not None)

    return _EMPHASIS.sub(_replace, text)


def read_docx_blocks(path: Path) -> tuple[list[str], list[str]]:
    """Return the paragraph texts and table cell texts of a Word document.

    Parameters
    ----------
    path:
        Location of the .docx file.

    Returns
    -------
    tuple of (paragraphs, table_cells)
        Paragraph texts in document order, and the flattened text of every
        table cell.
    """

    document = Document(str(path))
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    cells: list[str] = []
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                cells.append(cell.text)
    return paragraphs, cells


def count_question_marks(path: Path) -> tuple[int, int, int]:
    """Count literal question-mark characters in the document.

    The count deliberately includes every "?" character wherever it appears,
    including those inside a single paragraph that holds more than one
    question. This mirrors a literal character count of the source document
    rather than a count of distinct question sentences.

    Returns
    -------
    tuple of (total, in_paragraphs, in_tables)
    """

    paragraphs, cells = read_docx_blocks(path)
    in_paragraphs = sum(text.count(_QUESTION_SUFFIX) for text in paragraphs)
    in_tables = sum(text.count(_QUESTION_SUFFIX) for text in cells)
    return in_paragraphs + in_tables, in_paragraphs, in_tables


def extract_questions_from_docx(path: Path) -> list[str]:
    """Extract every question sentence from the source document.

    A paragraph qualifies when its stripped text ends with a question mark.
    Empty paragraphs and paragraphs that are only punctuation are ignored.
    """

    paragraphs, _ = read_docx_blocks(path)
    questions: list[str] = []
    for paragraph in paragraphs:
        text = paragraph.strip()
        if not text or not text.endswith(_QUESTION_SUFFIX):
            continue
        # Guard against trivial fragments such as a lone question mark.
        if len(text.strip(_QUESTION_SUFFIX).strip()) < 3:
            continue
        questions.append(text)
    return questions


def extract_answers(markdown_path: Path) -> list[Answer]:
    """Split the answers document into question/answer pairs.

    In the source document every question is a fully bolded line; the answer
    runs until the next bolded question line. Bolded sub-headings inside an
    answer are preserved as section markers so the reader can build a table of
    contents.
    """

    lines = markdown_path.read_text(encoding="utf-8").splitlines()
    answers: list[Answer] = []
    current_question: str | None = None
    buffer: list[str] = []
    sections: list[str] = []

    def _flush() -> None:
        nonlocal current_question, buffer, sections
        if current_question is None:
            buffer, sections = [], []
            return
        body_lines = [line for line in buffer if line.strip()]
        body = "\n\n".join(body_lines)
        plain = _strip_emphasis(body)
        answers.append(
            Answer(
                question=current_question,
                body=body,
                index=len(answers) + 1,
                word_count=len(plain.split()),
                sections=sections,
            )
        )
        buffer, sections = [], []

    for line in lines:
        stripped = line.strip()
        match = _BOLD_QUESTION.match(stripped)
        if match:
            candidate = match.group("text").strip()
            if candidate.endswith(_QUESTION_SUFFIX):
                _flush()
                current_question = candidate
                continue
            # A bolded sub-heading inside the current answer.
            if current_question is not None and stripped:
                sections.append(_strip_emphasis(candidate))
                buffer.append(stripped)
            continue
        if current_question is not None:
            buffer.append(line)

    _flush()
    return answers


def extract_source(path: Path, answers_markdown: Path) -> ExtractionResult:
    """Run the full extraction against the source document."""

    questions = extract_questions_from_docx(path)
    total_marks, _, _ = count_question_marks(path)
    paragraphs, _ = read_docx_blocks(path)
    document = Document(str(path))

    return ExtractionResult(
        questions=questions,
        question_mark_count=total_marks,
        paragraph_count=len(paragraphs),
        table_count=len(document.tables),
        answers=extract_answers(answers_markdown),
        source_path=path,
    )
