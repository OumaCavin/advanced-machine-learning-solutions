#!/usr/bin/env python3
"""Verify the rendered diagrams still match their Mermaid sources.

Byte-comparing the rendered SVG against a fresh render is unreliable: the
output depends on the Chromium build and the font metrics of the machine that
produced it, so identical sources can yield different bytes and fail a build
for no real reason.

What actually matters is the *content* of the diagram: the labels and the
structure. This checker re-renders every source into a temporary directory and
compares the text of the result against the committed SVG. A change to a
Mermaid source changes the labels and is caught; a different browser build
does not.
"""

from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

#: Text nodes inside an SVG.
_TEXT_PATTERN = re.compile(r"<text\b[^>]*>(.*?)</text>", re.DOTALL)
_SPAN_PATTERN = re.compile(r"<span\b[^>]*>(.*?)</span>", re.DOTALL)
_TAG_PATTERN = re.compile(r"<[^>]+>")
_WHITESPACE = re.compile(r"\s+")


def svg_text(svg: str) -> set[str]:
    """Return the set of visible text fragments in an SVG document."""

    fragments: set[str] = set()
    for pattern in (_TEXT_PATTERN, _SPAN_PATTERN):
        for match in pattern.finditer(svg):
            text = _TAG_PATTERN.sub(" ", match.group(1))
            text = _WHITESPACE.sub(" ", text).strip()
            if text:
                fragments.add(text)
    return fragments


def main() -> int:
    """Re-render the diagrams and compare their content with the committed SVG."""

    from pipeline.render_diagrams import render_all

    with tempfile.TemporaryDirectory() as temporary:
        output_dir = Path(temporary)
        results = render_all(output_dir=output_dir)
        if not results:
            print("No Mermaid sources were found to render.")
            return 1

        drifted: list[str] = []
        for result in results:
            if not result.ok:
                drifted.append(f"{result.name}.mmd failed to render: {result.error}")
                continue
            committed_path = PROJECT_ROOT / "app" / "assets" / "img" / "diagrams" / f"{result.name}.svg"
            if not committed_path.is_file():
                drifted.append(f"{result.name}.svg has not been committed")
                continue
            committed = svg_text(committed_path.read_text(encoding="utf-8"))
            fresh = svg_text(result.output.read_text(encoding="utf-8"))
            missing = committed - fresh
            added = fresh - committed
            if missing or added:
                detail = []
                if missing:
                    detail.append(f"{len(missing)} label(s) removed, e.g. {sorted(missing)[0]!r}")
                if added:
                    detail.append(f"{len(added)} label(s) added, e.g. {sorted(added)[0]!r}")
                drifted.append(f"{result.name}.svg is out of date: " + "; ".join(detail))

    if drifted:
        print("DIAGRAM DRIFT DETECTED")
        for item in drifted:
            print(f"  - {item}")
        print()
        print("Run 'make diagrams' and commit the result.")
        return 1

    print(f"No drift: {len(results)} rendered diagrams match their Mermaid sources.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
