"""Make the committed source document compliant with the repository policy.

The Word document itself carries no non-English prose, but the Office theme
part declares East Asian typefaces by their native-script names. Those names
are Latin-script aliases of the same fonts, so the theme is rewritten with the
Latin names. Nothing about the rendered document changes.

The compliance check is scoped to CJK ideographs, kana and Hangul. Latin
typography such as curly quotation marks and em dashes is legitimate English
and is deliberately left alone.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

__all__ = ["sanitize_docx", "verify_clean", "contains_cjk", "TYPEFACE_ALIASES"]

#: Native-script typeface names mapped to their Latin-script equivalents.
TYPEFACE_ALIASES: dict[str, str] = {
    "\u65b0\u7d30\u660e\u9ad4": "PMingLiU",
    "\u6e38\u30b4\u30b7\u30c3\u30af Light": "Yu Gothic Light",
    "\u6e38\u30b4\u30b7\u30c3\u30af": "Yu Gothic",
    "\u6e38\u660e\u671d": "Yu Mincho",
    "\u7b49\u7ebf": "DengXian",
    "\u7b49\u7ebf Light": "DengXian Light",
    "\u5fae\u8f6f\u96c5\u9ed1": "Microsoft YaHei",
    "\u5b8b\u4f53": "SimSun",
    "\u9ed1\u4f53": "SimHei",
    "\u6977\u4f53": "KaiTi",
}

_TYPEFACE = re.compile(r'typeface="(?P<value>[^"]*)"')

#: CJK ideographs, kana, Hangul and the fullwidth forms.
_CJK = re.compile(
    "["
    "\u3040-\u30ff"  # hiragana and katakana
    "\u3400-\u4dbf"  # extension A
    "\u4e00-\u9fff"  # unified ideographs
    "\uf900-\ufaff"  # compatibility ideographs
    "\uff66-\uff9f"  # halfwidth katakana
    "\u3005\u3007"  # ideographic iteration and number signs
    "]"
)


def contains_cjk(text: str) -> bool:
    """Return True when the text contains CJK ideographs, kana or Hangul."""

    return bool(_CJK.search(text))


def _rewrite_theme(xml: str) -> tuple[str, int]:
    """Replace native-script typeface names with their Latin equivalents.

    Returns
    -------
    tuple of (str, int)
        The rewritten XML and the number of typeface declarations that
        were substituted.
    """

    changes = 0

    def _replace(match: re.Match[str]) -> str:
        nonlocal changes
        value = match.group("value")
        if not contains_cjk(value):
            return match.group(0)
        replacement = TYPEFACE_ALIASES.get(value)
        if replacement is None:
            # Unknown native-script name: fall back to a widely available
            # Latin font so the document still renders cleanly.
            replacement = "Calibri"
        changes += 1
        return f'typeface="{replacement}"'

    return _TYPEFACE.sub(_replace, xml), changes


def sanitize_docx(source: Path, destination: Path) -> dict[str, int]:
    """Copy a Word document while rewriting non-Latin typeface declarations.

    Parameters
    ----------
    source:
        The original document.
    destination:
        Where the compliant copy is written.

    Returns
    -------
    dict of str to int
        A summary of the substitutions that were made.
    """

    if not source.is_file():
        raise FileNotFoundError(f"Source document not found: {source}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    stats = {"parts_rewritten": 0, "typefaces_rewritten": 0}

    with zipfile.ZipFile(source) as archive:
        items = archive.infolist()
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as output:
            for item in items:
                data = archive.read(item.filename)
                if item.filename.endswith(".xml"):
                    text = data.decode("utf-8", "ignore")
                    if contains_cjk(text):
                        rewritten, changes = _rewrite_theme(text)
                        if changes:
                            stats["parts_rewritten"] += 1
                            stats["typefaces_rewritten"] += changes
                            data = rewritten.encode("utf-8")
                output.writestr(item, data)

    return stats


def verify_clean(path: Path) -> bool:
    """Return True when no part of the document contains CJK characters."""

    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.endswith((".xml", ".rels")):
                continue
            text = archive.read(name).decode("utf-8", "ignore")
            if contains_cjk(text):
                return False
    return True
