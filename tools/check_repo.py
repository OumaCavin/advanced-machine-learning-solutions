#!/usr/bin/env python3
"""Repository compliance checks.

This script enforces the policies that the repository promises to keep:

1. No legacy vendor branding in any tracked file.
2. No CJK ideographs, kana or Hangul in any tracked file.
3. Every Mermaid source file is pure Mermaid, with no Markdown wrapper.
4. Every JSON payload parses and carries the expected keys.
5. Every asset referenced by the application exists on disk.
6. The Git identity is the project author.

Run it with: python tools/check_repo.py
Exit code 0 means every check passed.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

#: Vendor branding that must never appear in the repository. The terms are
#: assembled from fragments so that this checker does not flag its own source
#: file when it scans the repository.
_FORBIDDEN_TERM_PARTS = (
    ("mini", "max"),
    ("Mini", "Max", " Agent"),
    ("agent@", "mini", "max.com"),
)

FORBIDDEN_TERMS: tuple[str, ...] = tuple(
    "".join(parts) for parts in _FORBIDDEN_TERM_PARTS
)

#: The identity that must author every commit in the repository.
EXPECTED_AUTHOR_NAME = "OumaCavin"
EXPECTED_AUTHOR_EMAIL = "cavin.otieno012@gmail.com"

#: The conventional commit subject format.
COMMIT_SUBJECT_PATTERN = re.compile(
    r"^(build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test)"
    r"(\([a-z0-9._/-]+\))?!?: .+"
)

#: CJK ideographs, kana, Hangul and the fullwidth forms.
CJK_PATTERN = re.compile(
    "["
    "\u3040-\u30ff"
    "\u3400-\u4dbf"
    "\u4e00-\u9fff"
    "\uf900-\ufaff"
    "\uff66-\uff9f"
    "\u3005\u3007"
    "]"
)

#: A Markdown code fence.
CODE_FENCE = chr(96) * 3

#: Directories that are not part of the published repository.
EXCLUDED_DIRECTORIES = {
    ".git", ".mavis", ".watermark", ".claude", "browser", "node_modules",
    "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".home",
    ".venv", "venv", "tmp",
}

EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".so", ".zip", ".log"}

BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".woff", ".woff2", ".docx",
}


@dataclass
class Report:
    """Accumulates check results."""

    failures: list[str] = field(default_factory=list)
    checks: int = 0

    def ok(self, message: str) -> None:
        self.checks += 1
        print(f"  ok    {message}")

    def fail(self, message: str) -> None:
        self.checks += 1
        self.failures.append(message)
        print(f"  FAIL  {message}")

    def section(self, title: str) -> None:
        print(f"\n{title}")


def tracked_files(root: Path) -> list[Path]:
    """Return the files git is tracking, falling back to a directory walk."""

    try:
        output = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True, text=True, timeout=60, check=True,
        ).stdout
        files = [root / name for name in output.split("\0") if name]
        if files:
            return files
    except Exception:
        pass

    collected: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if EXCLUDED_DIRECTORIES & set(path.relative_to(root).parts):
            continue
        if path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        collected.append(path)
    return collected


def check_branding(report: Report, files: list[Path]) -> None:
    """No file may reference the retired vendor branding."""

    report.section("Branding")
    offenders: list[str] = []
    for path in files:
        if path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        lowered = text.lower()
        for term in FORBIDDEN_TERMS:
            if term.lower() in lowered:
                offenders.append(f"{path.relative_to(PROJECT_ROOT)} contains '{term}'")
    if offenders:
        for offender in offenders:
            report.fail(offender)
    else:
        report.ok(f"no retired branding in {len(files)} tracked files")


def check_language(report: Report, files: list[Path]) -> None:
    """No file may contain CJK characters."""

    report.section("Language")
    offenders: list[str] = []
    for path in files:
        if path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        match = CJK_PATTERN.search(text)
        if match:
            line = text[: match.start()].count("\n") + 1
            offenders.append(
                f"{path.relative_to(PROJECT_ROOT)}:{line} contains '{match.group(0)}'"
            )
    if offenders:
        for offender in offenders:
            report.fail(offender)
    else:
        report.ok("English only: no CJK characters in any tracked file")


def check_mermaid_purity(report: Report, root: Path) -> None:
    """Every .mmd file must contain pure Mermaid syntax."""

    report.section("Mermaid sources")
    sources = sorted((root / "diagrams").glob("*.mmd"))
    if not sources:
        report.fail("no Mermaid sources found under diagrams/")
        return
    for source in sources:
        text = source.read_text(encoding="utf-8")
        problems: list[str] = []
        if text.lstrip().startswith(CODE_FENCE):
            problems.append("starts with a code fence")
        if text.lstrip().startswith("#"):
            problems.append("starts with a Markdown header")
        if CODE_FENCE in text:
            problems.append("contains a code fence")
        if not text.strip():
            problems.append("is empty")
        if problems:
            report.fail(f"{source.name}: {', '.join(problems)}")
        else:
            report.ok(f"{source.name} is pure Mermaid")


def check_json_payloads(report: Report, root: Path) -> None:
    """The committed payloads must parse and carry the expected keys."""

    report.section("JSON payloads")
    expectations = {
        "app/data/analysis.json": {"stats", "themes", "groups", "meta", "thresholds"},
        "app/data/questions.json": None,
        "app/data/answers.json": None,
    }
    for relative, required in expectations.items():
        path = root / relative
        if not path.is_file():
            report.fail(f"{relative} is missing")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            report.fail(f"{relative} is not valid JSON: {error}")
            continue
        if required is not None:
            missing = required - set(data)
            if missing:
                report.fail(f"{relative} is missing keys: {sorted(missing)}")
                continue
        if isinstance(data, list) and not data:
            report.fail(f"{relative} is empty")
            continue
        report.ok(f"{relative} parses")


def check_asset_references(report: Report, root: Path) -> None:
    """Every local asset referenced by the application must exist."""

    report.section("Asset references")
    html_path = root / "app" / "index.html"
    if not html_path.is_file():
        report.fail("app/index.html is missing")
        return
    html = html_path.read_text(encoding="utf-8")
    references = set(
        re.findall(r'(?:src|href)="(?!https?://|#|mailto:)([^"]+)"', html)
    )
    missing: list[str] = []
    for reference in sorted(references):
        target = root / "app" / reference.lstrip("./")
        if not target.exists():
            missing.append(reference)
    if missing:
        for reference in missing:
            report.fail(f"app/index.html references missing asset '{reference}'")
    else:
        report.ok(f"all {len(references)} local asset references resolve")


def check_diagrams_rendered(report: Report, root: Path) -> None:
    """Every Mermaid source must have a rendered SVG companion."""

    report.section("Rendered diagrams")
    sources = sorted((root / "diagrams").glob("*.mmd"))
    for source in sources:
        svg = root / "app" / "assets" / "img" / "diagrams" / f"{source.stem}.svg"
        if not svg.is_file():
            report.fail(f"{source.stem}.svg has not been rendered")
            continue
        content = svg.read_text(encoding="utf-8")
        if "<svg" not in content:
            report.fail(f"{source.stem}.svg is not an SVG document")
            continue
        report.ok(f"{source.stem}.svg rendered ({svg.stat().st_size:,} bytes)")


def check_screenshots(report: Report, root: Path) -> None:
    """The screenshot set used by the README must be present."""

    report.section("Screenshots")
    directory = root / "screenshots"
    shots = sorted(directory.glob("*.png")) if directory.is_dir() else []
    if len(shots) < 5:
        report.fail(f"only {len(shots)} screenshots found, expected at least 5")
        return
    for shot in shots:
        if shot.stat().st_size < 4096:
            report.fail(f"{shot.name} is suspiciously small")
    report.ok(f"{len(shots)} screenshots present")


def check_git_identity(report: Report, root: Path) -> None:
    """The local Git identity, when one is configured, must be the author's."""

    report.section("Git identity")
    for key, expected in (
        ("user.name", EXPECTED_AUTHOR_NAME),
        ("user.email", EXPECTED_AUTHOR_EMAIL),
    ):
        try:
            actual = subprocess.run(
                ["git", "-C", str(root), "config", "--get", key],
                capture_output=True, text=True, timeout=30,
            ).stdout.strip()
        except Exception:
            actual = ""
        if not actual:
            # Continuous integration runners have no configured identity.
            # Authorship is enforced by the commit audit instead.
            report.ok(f"{key} is not set in this environment")
            continue
        if actual == expected:
            report.ok(f"{key} is {actual}")
        else:
            report.fail(f"{key} is '{actual}', expected '{expected}'")


def check_commit_authorship(report: Report, root: Path) -> None:
    """Every commit must be the author's and follow the conventional format.

    This is the guarantee the project makes about its history, so it is
    checked against the committed history rather than the local configuration.
    """

    report.section("Commit authorship")
    try:
        output = subprocess.run(
            [
                "git", "-C", str(root), "log",
                "--format=%an%x00%ae%x00%cn%x00%ce%x00%s%x1e",
            ],
            capture_output=True, text=True, timeout=60, check=True,
        ).stdout
    except Exception as error:  # noqa: BLE001 - report and continue
        report.fail(f"could not read the commit history: {error}")
        return

    records = [record for record in output.split("\x1e") if record.strip()]
    if not records:
        report.fail("the repository has no commits")
        return

    problems: list[str] = []
    for record in records:
        fields = record.strip("\n").split("\x00")
        if len(fields) != 5:
            problems.append("a commit record could not be parsed")
            continue
        author_name, author_email, committer_name, committer_email, subject = fields
        short = subject.splitlines()[0] if subject else ""
        if author_name != EXPECTED_AUTHOR_NAME or author_email != EXPECTED_AUTHOR_EMAIL:
            problems.append(f"author is '{author_name} <{author_email}>'")
        if committer_name != EXPECTED_AUTHOR_NAME or committer_email != EXPECTED_AUTHOR_EMAIL:
            problems.append(f"committer is '{committer_name} <{committer_email}>'")
        if not COMMIT_SUBJECT_PATTERN.match(short):
            problems.append(f"subject '{short}' does not follow <type>(<scope>): <description>")

    if problems:
        for problem in problems:
            report.fail(problem)
    else:
        report.ok(
            f"all {len(records)} commits are authored by {EXPECTED_AUTHOR_NAME} "
            "and follow the conventional commit format"
        )


def main() -> int:
    """Run every check and report the outcome."""

    print("Repository compliance report")
    print("=" * 60)
    report = Report()
    files = tracked_files(PROJECT_ROOT)

    check_branding(report, files)
    check_language(report, files)
    check_mermaid_purity(report, PROJECT_ROOT)
    check_json_payloads(report, PROJECT_ROOT)
    check_asset_references(report, PROJECT_ROOT)
    check_diagrams_rendered(report, PROJECT_ROOT)
    check_screenshots(report, PROJECT_ROOT)
    check_git_identity(report, PROJECT_ROOT)
    check_commit_authorship(report, PROJECT_ROOT)

    print()
    print("=" * 60)
    if report.failures:
        print(f"FAILED: {len(report.failures)} of {report.checks} checks did not pass")
        for failure in report.failures:
            print(f"  - {failure}")
        return 1
    print(f"PASSED: all {report.checks} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
