"""Command line entry point for the pipeline.

Usage
-----
    python -m pipeline build          # full build: sanitise, classify, emit
    python -m pipeline sanitize       # rewrite the source document only
    python -m pipeline diagrams       # render the Mermaid diagrams to SVG
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pipeline.build_site import build_payload, write_payload
from pipeline.extract import extract_source
from pipeline.sanitize_docx import sanitize_docx, verify_clean

PROJECT_ROOT = Path(__file__).resolve().parent.parent

#: The committed source document. It is the sanitised form of the original
#: assignment file: the text is untouched, but the Office theme declares its
#: typefaces with Latin-script names so the repository stays English only.
#: Re-running the sanitiser over it is a no-op, which keeps the build
#: idempotent.
COMMITTED_DOCX = (
    PROJECT_ROOT / "data" / "source" / "advanced-machine-learning-answers-final.docx"
)
ANSWERS_MARKDOWN = PROJECT_ROOT / "data" / "raw" / "advanced_ml_answers.md"
APP_DATA_DIR = PROJECT_ROOT / "app" / "data"
REPORT_PATH = PROJECT_ROOT / "reports" / "question-analysis.md"


def _build() -> int:
    """Run the complete build."""

    print("Sanitising the source document ...")
    staging = COMMITTED_DOCX.with_name(COMMITTED_DOCX.name + ".staging")
    stats = sanitize_docx(COMMITTED_DOCX, staging)
    staging.replace(COMMITTED_DOCX)
    print(f"  typeface declarations rewritten: {stats['typefaces_rewritten']}")
    if not verify_clean(COMMITTED_DOCX):
        print("  ERROR: the sanitised document still contains non-Latin characters")
        return 1
    print("  verified: document is free of non-Latin characters")

    print("Extracting questions and answers ...")
    extraction = extract_source(COMMITTED_DOCX, ANSWERS_MARKDOWN)
    print(f"  literal question marks: {extraction.question_mark_count}")
    print(f"  questions extracted  : {len(extraction.questions)}")
    print(f"  answers parsed       : {len(extraction.answers)}")

    print("Classifying and building the site payload ...")
    payload = build_payload(extraction)
    write_payload(payload, APP_DATA_DIR, REPORT_PATH)
    stats_out = payload.analysis["stats"]
    assert isinstance(stats_out, dict)
    print(f"  unique               : {stats_out['uniqueCount']}")
    print(f"  duplicate            : {stats_out['duplicateCount']}")
    print(f"  near-duplicate       : {stats_out['nearDuplicateCount']}")
    print(f"  clusters             : {stats_out['clusterCount']}")
    print(f"  themes               : {stats_out['themeCount']}")
    print(f"  wrote {APP_DATA_DIR} and {REPORT_PATH}")
    return 0


def _sanitize() -> int:
    """Rewrite the committed source document only."""

    staging = COMMITTED_DOCX.with_name(COMMITTED_DOCX.name + ".staging")
    stats = sanitize_docx(COMMITTED_DOCX, staging)
    staging.replace(COMMITTED_DOCX)
    print(f"typeface declarations rewritten: {stats['typefaces_rewritten']}")
    return 0 if verify_clean(COMMITTED_DOCX) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pipeline", description=__doc__)
    parser.add_argument(
        "command",
        choices=["build", "sanitize", "diagrams"],
        help="the pipeline stage to run",
    )
    arguments = parser.parse_args(argv)

    if arguments.command == "build":
        return _build()
    if arguments.command == "sanitize":
        return _sanitize()

    from pipeline.render_diagrams import render_all

    rendered = render_all()
    print(f"rendered {len(rendered)} diagrams")
    return 0


if __name__ == "__main__":
    sys.exit(main())
