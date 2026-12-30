"""Render the Mermaid diagram sources to standalone SVG files.

The renderer drives a headless Chromium through Playwright and calls the
Mermaid API that is vendored under tools/vendor. Because Mermaid runs inside
the browser, the output is exactly what a reader would see, and the result is
a self-contained SVG that can be inlined into the page or committed to the
repository as an artefact.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

__all__ = ["render_all", "manifest", "RenderResult", "MERMAID_JS"]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIAGRAM_SOURCE_DIR = PROJECT_ROOT / "diagrams"
DIAGRAM_OUTPUT_DIR = PROJECT_ROOT / "app" / "assets" / "img" / "diagrams"
MERMAID_JS = PROJECT_ROOT / "tools" / "vendor" / "mermaid.min.js"

#: A page that loads Mermaid and exposes a render helper.
_RENDER_PAGE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body { margin: 0; padding: 16px; background: #ffffff; font-family: "Segoe UI", Arial, sans-serif; }
  #host { display: inline-block; }
</style>
</head>
<body>
<div id="host"></div>
<script src="./mermaid.min.js"></script>
<script>
  window.__renderDiagram = async function (definition, id) {
    mermaid.initialize({
      startOnLoad: false,
      theme: "base",
      securityLevel: "loose",
      flowchart: { htmlLabels: true, useMaxWidth: false, curve: "basis" },
      themeVariables: {
        fontFamily: "Segoe UI, Arial, sans-serif",
        fontSize: "14px",
        primaryColor: "#eef2ff",
        primaryTextColor: "#0f172a",
        primaryBorderColor: "#4f46e5",
        lineColor: "#64748b",
        secondaryColor: "#d1fae5",
        tertiaryColor: "#fef3c7",
        clusterBkg: "#f1f5f9",
        clusterBorder: "#cbd5e1",
        edgeLabelBackground: "#ffffff",
        titleColor: "#334155"
      }
    });
    const result = await mermaid.render(id, definition, undefined);
    document.getElementById("host").innerHTML = result.svg;
    return result.svg;
  };
  window.__mermaidReady = true;
</script>
</body>
</html>
"""


@dataclass(slots=True)
class RenderResult:
    """Outcome of rendering one diagram."""

    name: str
    source: Path
    output: Path
    ok: bool
    bytes: int = 0
    error: str = ""


def _require_mermaid() -> Path:
    if not MERMAID_JS.is_file():
        raise FileNotFoundError(
            f"Mermaid runtime not found at {MERMAID_JS}. "
            "Restore tools/vendor/mermaid.min.js before rendering."
        )
    return MERMAID_JS


def render_all(source_dir: Path | None = None, output_dir: Path | None = None) -> list[RenderResult]:
    """Render every Mermaid source file into an SVG artefact.

    Returns
    -------
    list of RenderResult
        One entry per diagram, in alphabetical order of source file name.
    """

    from playwright.sync_api import sync_playwright

    source_dir = source_dir or DIAGRAM_SOURCE_DIR
    output_dir = output_dir or DIAGRAM_OUTPUT_DIR
    _require_mermaid()
    output_dir.mkdir(parents=True, exist_ok=True)

    sources = sorted(source_dir.glob("*.mmd"))
    if not sources:
        return []

    results: list[RenderResult] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            page = browser.new_page(viewport={"width": 1600, "height": 1200})

            # The harness must be served from a file:// document, otherwise
            # the browser blocks the sibling script load as a cross-origin
            # request from an about:blank page.
            harness = MERMAID_JS.parent / "_render_harness.html"
            harness.write_text(
                _RENDER_PAGE.replace("./mermaid.min.js", "./" + MERMAID_JS.name),
                encoding="utf-8",
            )
            page.goto(harness.as_uri(), wait_until="load")
            page.wait_for_function(
                "typeof window.mermaid !== 'undefined' "
                "&& typeof window.mermaid.render === 'function'",
                timeout=60000,
            )

            for index, source in enumerate(sources):
                definition = source.read_text(encoding="utf-8").strip()
                output = output_dir / f"{source.stem}.svg"
                try:
                    svg = page.evaluate(
                        "async ([definition, id]) => await window.__renderDiagram(definition, id)",
                        [definition, f"diagram-{index}"],
                    )
                    if not svg or "<svg" not in svg:
                        raise ValueError("renderer returned no SVG")
                    output.write_text(svg, encoding="utf-8")
                    results.append(
                        RenderResult(
                            name=source.stem,
                            source=source,
                            output=output,
                            ok=True,
                            bytes=len(svg),
                        )
                    )
                    print(f"  rendered {source.stem}.svg ({len(svg):,} bytes)")
                except Exception as error:  # noqa: BLE001 - report and continue
                    results.append(
                        RenderResult(
                            name=source.stem,
                            source=source,
                            output=output,
                            ok=False,
                            error=str(error)[:400],
                        )
                    )
                    print(f"  FAILED   {source.stem}.mmd: {str(error)[:200]}")
        finally:
            browser.close()
            harness.unlink(missing_ok=True)

    return results


def manifest(output_dir: Path | None = None) -> str:
    """Return a JSON manifest of the rendered diagrams."""

    output_dir = output_dir or DIAGRAM_OUTPUT_DIR
    entries = []
    for path in sorted(output_dir.glob("*.svg")):
        entries.append({"name": path.stem, "bytes": path.stat().st_size})
    return json.dumps(entries, indent=2)
