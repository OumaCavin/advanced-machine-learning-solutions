#!/usr/bin/env python3
"""Detect drift between the committed artefacts and a fresh pipeline run.

The pipeline is deterministic, so regenerating the payload must reproduce the
committed files byte for byte. The only field that legitimately changes is
the generation date, which is normalised before the comparison.

Run it with: python tools/check_drift.py
Exit code 0 means the committed artefacts are up to date.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

#: Artefacts that the pipeline owns.
ARTEFACTS = (
    "app/data/analysis.json",
    "app/data/questions.json",
    "app/data/answers.json",
    "reports/question-analysis.md",
    "data/source/advanced-machine-learning-answers-final.docx",
)

#: The generation date is normalised away before comparing.
_DATE_PATTERN = re.compile(r'"generatedOn":\s*"[^"]*"')


def _normalise(name: str, text: str) -> str:
    """Remove the only legitimately volatile field from a payload."""

    if name.endswith("analysis.json"):
        return _DATE_PATTERN.sub('"generatedOn": "<date>"', text)
    return text


def main() -> int:
    """Rebuild the artefacts and report any difference."""

    before: dict[str, bytes | str | None] = {}
    for relative in ARTEFACTS:
        path = PROJECT_ROOT / relative
        if not path.is_file():
            before[relative] = None
        elif path.suffix in {".json", ".md"}:
            before[relative] = path.read_text(encoding="utf-8")
        else:
            before[relative] = path.read_bytes()

    result = subprocess.run(
        [sys.executable, "-m", "pipeline", "build"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=900,
    )
    if result.returncode != 0:
        print("The pipeline failed to run:")
        print(result.stdout)
        print(result.stderr)
        return 1

    drifted: list[str] = []
    for relative in ARTEFACTS:
        path = PROJECT_ROOT / relative
        if not path.is_file():
            drifted.append(f"{relative} was not produced")
            continue
        previous = before[relative]
        if previous is None:
            drifted.append(f"{relative} is newly produced and must be committed")
            continue
        if isinstance(previous, bytes):
            if previous != path.read_bytes():
                drifted.append(f"{relative} differs from a fresh pipeline run")
            continue
        current = path.read_text(encoding="utf-8")
        if _normalise(relative, previous) != _normalise(relative, current):
            drifted.append(f"{relative} differs from a fresh pipeline run")

    if drifted:
        print("DRIFT DETECTED")
        for item in drifted:
            print(f"  - {item}")
        print()
        print("Run 'make build' and commit the result.")
        return 1

    print(f"No drift: {len(ARTEFACTS)} artefacts match a fresh pipeline run.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
