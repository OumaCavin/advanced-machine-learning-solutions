"""Data pipeline for the SDS 6217 question atlas.

The package is organised as a set of narrow layers:

* pipeline.extract - read the source document and its answers.
* pipeline.classify - detect duplicates, near-duplicates and themes.
* pipeline.build_site - emit the JSON payload consumed by the site.
* pipeline.sanitize_docx - make the committed source document compliant.
* pipeline.render_diagrams - render the Mermaid diagrams to SVG.

Run the whole pipeline with: python -m pipeline build
"""

from __future__ import annotations

__version__ = "1.0.0"
__all__ = ["__version__"]
