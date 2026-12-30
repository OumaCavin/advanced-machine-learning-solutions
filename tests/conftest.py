"""Shared fixtures for the pipeline test suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture(scope="session")
def project_root() -> Path:
    """The repository root."""

    return PROJECT_ROOT


@pytest.fixture(scope="session")
def source_docx(project_root: Path) -> Path:
    """The sanitised copy of the source document that the pipeline commits."""

    return project_root / "data" / "source" / "advanced-machine-learning-answers-final.docx"


@pytest.fixture(scope="session")
def answers_markdown(project_root: Path) -> Path:
    """The extracted answers in Markdown form."""

    return project_root / "data" / "raw" / "advanced_ml_answers.md"


@pytest.fixture(scope="session")
def questions_file(project_root: Path) -> Path:
    """The flat list of extracted questions."""

    return project_root / "data" / "raw" / "all_questions.txt"
