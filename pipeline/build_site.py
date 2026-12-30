"""Build the static site payload from the source document.

The module produces three JSON documents that the browser application loads
at runtime, plus a Markdown audit report:

* "app/data/analysis.json" - headline statistics, theme breakdown and the
  duplicate clusters.
* "app/data/questions.json" - the full inventory of questions with their
  classification, theme, retention decision and answer link.
* "app/data/answers.json" - the model-written answers, pre-rendered to
  HTML so the browser does not need a Markdown runtime.
* "reports/question-analysis.md" - the human readable audit.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from pipeline.classify import (
    ClassificationResult,
    QuestionRecord,
    classify_questions,
    normalize,
)
from pipeline.extract import Answer, ExtractionResult

__all__ = [
    "SitePayload",
    "build_payload",
    "match_answers",
    "markdown_to_html",
    "write_payload",
]

#: Inline Markdown constructs understood by the renderer.
_INLINE_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\*\*(?P<text>.+?)\*\*"), r"<strong>\g<text></strong>"),
    (re.compile(r"(?<![\w*])\*(?P<text>[^*\n]+?)\*(?![\w*])"), r"<em>\g<text></em>"),
    (re.compile(r"\x60(?P<text>[^\x60\n]+)\x60"), r"<code>\g<text></code>"),
)

#: Similarity floor for attaching an answer to a question that is not a
#: verbatim match of any answer heading.
ANSWER_MATCH_THRESHOLD = 0.62


@dataclass(slots=True)
class SitePayload:
    """The complete set of artefacts produced by the build step."""

    analysis: dict[str, object]
    questions: list[dict[str, object]]
    answers: list[dict[str, object]]
    report: str


def markdown_to_html(text: str) -> str:
    """Render the Markdown subset used by the answers document into HTML.

    Handles paragraphs, bold, italic and inline code. Everything else is
    treated as plain text and HTML-escaped, so the output can be injected
    into the page safely.
    """

    paragraphs = [block.strip() for block in re.split(r"\n\s*\n", text) if block.strip()]
    rendered: list[str] = []
    for paragraph in paragraphs:
        escaped = html.escape(paragraph)
        escaped = escaped.replace("\n", "<br>")
        for pattern, replacement in _INLINE_RULES:
            escaped = pattern.sub(replacement, escaped)
        rendered.append(f"<p>{escaped}</p>")
    return "\n".join(rendered)


def _similarity(left: str, right: str) -> float:
    """Token-set Jaccard similarity, used for answer matching."""

    if not left or not right:
        return 0.0
    left_tokens = set(left.split())
    right_tokens = set(right.split())
    if not left_tokens or not right_tokens:
        return 0.0
    shared = left_tokens & right_tokens
    if not shared:
        return 0.0
    return len(shared) / len(left_tokens | right_tokens)


def match_answers(
    records: list[QuestionRecord],
    answers: list[Answer],
) -> dict[int, tuple[int | None, float]]:
    """Attach an answer to every question that has one.

    Answers are indexed by their normalised heading. Questions that are not a
    verbatim match - for example the exam-styled variants such as
    "7 / 15 When a dataset is imbalanced ..." - are matched by fuzzy
    similarity, and the achieved similarity is returned so the interface can
    flag a weak link.

    Returns
    -------
    dict of int to tuple of (int or None, float)
        Maps a question id to its answer id and the match confidence.
    """

    index: dict[str, int] = {}
    for answer in answers:
        index.setdefault(normalize(answer.question), answer.index)

    answer_norms = {answer.index: normalize(answer.question) for answer in answers}

    matches: dict[int, tuple[int | None, float]] = {}
    for record in records:
        normalized = normalize(record.text)
        if normalized in index:
            matches[record.id] = (index[normalized], 1.0)
            continue
        best_id: int | None = None
        best_score = 0.0
        for answer_id, answer_norm in answer_norms.items():
            score = _similarity(normalized, answer_norm)
            if score > best_score:
                best_score = score
                best_id = answer_id
        if best_id is not None and best_score >= ANSWER_MATCH_THRESHOLD:
            matches[record.id] = (best_id, round(best_score, 4))
        else:
            matches[record.id] = (None, round(best_score, 4))
    return matches


@dataclass(slots=True)
class ThemeStats:
    """The per-theme breakdown used by the charts and the report."""

    key: str
    label: str
    description: str
    count: int
    unique: int = 0
    duplicate: int = 0
    near_duplicate: int = 0

    def as_dict(self) -> dict[str, object]:
        """Render the breakdown for the JSON payload."""

        return {
            "key": self.key,
            "label": self.label,
            "description": self.description,
            "count": self.count,
            "unique": self.unique,
            "duplicate": self.duplicate,
            "near_duplicate": self.near_duplicate,
        }


def _theme_payload(result: ClassificationResult) -> list[ThemeStats]:
    """Build the per-theme breakdown used by the charts."""

    from pipeline.classify import THEMES

    by_key = {theme.key: theme for theme in THEMES}
    rows: dict[str, ThemeStats] = {}
    for key, count in result.theme_counts.items():
        theme = by_key.get(key)
        rows[key] = ThemeStats(
            key=key,
            label=theme.label if theme else key,
            description=theme.description if theme else "",
            count=count,
        )
    for record in result.records:
        row = rows.get(record.theme)
        if row is None:
            continue
        if record.classification == "duplicate":
            row.duplicate += 1
        elif record.classification == "near-duplicate":
            row.near_duplicate += 1
        else:
            row.unique += 1
    return sorted(rows.values(), key=lambda row: -row.count)


def build_payload(extraction: ExtractionResult) -> SitePayload:
    """Turn the extraction into the artefacts the site consumes."""

    result = classify_questions(extraction.questions)
    matches = match_answers(result.records, extraction.answers)

    questions: list[dict[str, object]] = []
    for record in result.records:
        answer_id, confidence = matches.get(record.id, (None, 0.0))
        record.answer_id = answer_id
        questions.append(
            {
                "id": record.id,
                "text": record.text,
                "theme": record.theme,
                "themeLabel": record.theme_label,
                "classification": record.classification,
                "groupId": record.group_id,
                "canonicalId": record.canonical_id,
                "similarity": record.similarity,
                "recommendation": record.recommendation,
                "rationale": record.rationale,
                "answerId": answer_id,
                "answerConfidence": confidence,
                "isExamVariant": record.is_exam_variant,
                "wordCount": len(record.text.split()),
            }
        )

    groups = [
        {
            "groupId": group.group_id,
            "canonicalId": group.canonical_id,
            "canonicalText": group.canonical_text,
            "members": group.members,
            "exactMembers": group.exact_members,
            "nearMembers": group.near_members,
            "maxSimilarity": group.max_similarity,
            "size": len(group.members),
        }
        for group in result.groups
    ]

    classification_counts = {"unique": 0, "duplicate": 0, "near-duplicate": 0}
    for record in result.records:
        classification_counts[record.classification] += 1

    linked = sum(1 for record in result.records if record.answer_id is not None)
    total_words = sum(answer.word_count for answer in extraction.answers)

    # The source document contains question headings that are never followed
    # by an answer. Those questions are recorded so the gap stays visible
    # rather than being silently absorbed.
    unanswered = [
        {"id": answer.index, "question": answer.question}
        for answer in extraction.answers
        if not answer.body.strip()
    ]
    answered = len(extraction.answers) - len(unanswered)

    analysis: dict[str, object] = {
        "generatedOn": date.today().isoformat(),
        "meta": {
            "programme": "MSc Public Health Data Science",
            "name": "Cavin Otieno Ouma",
            "registrationNumber": "SDS6/46982/2024",
            "courseUnit": "SDS 6217 Advanced Machine Learning",
            "institution": "University of Nairobi, Department of Mathematics",
            "author": "Cavin Otieno Ouma",
            "email": "cavin.otieno012@gmail.com",
        },
        "stats": {
            "questionMarkCount": extraction.question_mark_count,
            "questionCount": len(result.records),
            "answerCount": len(extraction.answers),
            "uniqueCount": classification_counts["unique"],
            "duplicateCount": classification_counts["duplicate"],
            "nearDuplicateCount": classification_counts["near-duplicate"],
            "clusterCount": len(result.groups),
            "linkedAnswerCount": linked,
            "themeCount": len(result.theme_counts),
            "paragraphCount": extraction.paragraph_count,
            "tableCount": extraction.table_count,
            "answerWordCount": total_words,
            "answeredCount": answered,
            "unansweredCount": len(unanswered),
        },
        "thresholds": result.thresholds,
        "themes": [theme.as_dict() for theme in _theme_payload(result)],
        "groups": groups,
        "unansweredQuestions": unanswered,
    }

    answers = [
        {
            "id": answer.index,
            "question": answer.question,
            "wordCount": answer.word_count,
            "sections": answer.sections,
            "answered": bool(answer.body.strip()),
            "html": markdown_to_html(answer.body),
        }
        for answer in extraction.answers
    ]

    return SitePayload(
        analysis=analysis,
        questions=questions,
        answers=answers,
        report=_build_report(extraction, result, matches),
    )


def _build_report(
    extraction: ExtractionResult,
    result: ClassificationResult,
    matches: dict[int, tuple[int | None, float]],
) -> str:
    """Render the human readable audit report."""

    stats = {
        "questionMarkCount": extraction.question_mark_count,
        "questionCount": len(result.records),
        "uniqueCount": sum(1 for r in result.records if r.classification == "unique"),
        "duplicateCount": sum(1 for r in result.records if r.classification == "duplicate"),
        "nearDuplicateCount": sum(
            1 for r in result.records if r.classification == "near-duplicate"
        ),
        "clusterCount": len(result.groups),
    }
    linked = sum(1 for value in matches.values() if value[0] is not None)
    unanswered_count = sum(1 for answer in extraction.answers if not answer.body.strip())

    lines: list[str] = []
    lines.append("# Question Analysis and Duplicate Audit")
    lines.append("")
    lines.append("**Course Unit:** SDS 6217 Advanced Machine Learning  ")
    lines.append("**Programme:** MSc Public Health Data Science  ")
    lines.append("**Name:** Cavin Otieno Ouma  ")
    lines.append("**Registration Number:** SDS6/46982/2024  ")
    lines.append("**Institution:** University of Nairobi, Department of Mathematics")
    lines.append("")
    lines.append("## 1. Summary Statistics")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("| --- | --- |")
    lines.append(
        f"| Literal question-mark count in the source document | {stats['questionMarkCount']} |"
    )
    lines.append(f"| Distinct questions extracted | {stats['questionCount']} |")
    lines.append(f"| Unique questions | {stats['uniqueCount']} |")
    lines.append(f"| Exact duplicates | {stats['duplicateCount']} |")
    lines.append(f"| Near-duplicates (reworded) | {stats['nearDuplicateCount']} |")
    lines.append(f"| Duplicate clusters | {stats['clusterCount']} |")
    lines.append(f"| Questions linked to a written answer | {linked} |")
    lines.append(
        f"| Answer headings with no answer body in the source | {unanswered_count} |"
    )
    lines.append("")
    lines.append("## 2. Method")
    lines.append("")
    lines.append(
        "Questions are normalised by lower-casing, removing Markdown emphasis, "
        "stripping the leading exam marker (for example \"7 / 15 \"), removing "
        "punctuation and dropping stop words. Two questions with an identical "
        "normalised form are exact duplicates. Remaining pairs are compared with "
        "two independent signals, TF-IDF cosine similarity over the normalised "
        "token set and the difflib character ratio. A pair is treated as a "
        "near-duplicate when either signal clears its threshold "
        f"(cosine >= {result.thresholds['cosine']:.2f} or "
        f"ratio >= {result.thresholds['sequence']:.2f})."
    )
    lines.append("")
    lines.append(
        "Clusters are built by anchoring every question to the canonical "
        "representative of an existing cluster rather than to every member. "
        "This avoids single-linkage chaining, which would otherwise merge "
        "unrelated questions through intermediate matches. After clustering, the "
        "clearest phrasing is re-elected as canonical and any member that no "
        "longer clears the threshold is ejected into a cluster of its own."
    )
    lines.append("")
    lines.append("## 3. Thematic Grouping")
    lines.append("")
    lines.append("| Theme | Questions | Unique | Duplicate | Near-duplicate |")
    lines.append("| --- | --- | --- | --- | --- |")
    for theme in _theme_payload(result):
        lines.append(
            f"| {theme.label} | {theme.count} | {theme.unique} | "
            f"{theme.duplicate} | {theme.near_duplicate} |"
        )
    lines.append("")
    lines.append("## 4. Duplicate and Near-Duplicate Audit")
    lines.append("")
    for group in result.groups:
        lines.append(f"### Cluster {group.group_id} (size {len(group.members)})")
        lines.append("")
        lines.append(f"**Retain - Q{group.canonical_id}:** {group.canonical_text}")
        lines.append("")
        for member in group.members:
            if member == group.canonical_id:
                continue
            record = next(r for r in result.records if r.id == member)
            kind = "Duplicate" if record.classification == "duplicate" else "Near-duplicate"
            lines.append(
                f"- {kind} - Q{member} ({record.similarity * 100:.1f}%): {record.text}"
            )
        lines.append("")
    lines.append("## 5. Retention Recommendations")
    lines.append("")
    retain = sum(1 for r in result.records if r.recommendation == "retain")
    merge = sum(1 for r in result.records if r.recommendation == "merge")
    consolidate = sum(1 for r in result.records if r.recommendation == "consolidate")
    lines.append(f"- **Retain** {retain} canonical questions, one per cluster.")
    lines.append(
        f"- **Merge** {merge} exact duplicates into their canonical question."
    )
    lines.append(
        f"- **Consolidate** {consolidate} reworded variants into their canonical "
        "question, keeping the more comprehensive phrasing."
    )
    lines.append("")
    lines.append(
        f"A pruned question set of **{retain}** questions therefore covers every "
        "concept in the source document without repeating an assessment item."
    )
    lines.append("")
    lines.append("## 6. Coverage Gap")
    lines.append("")
    if unanswered_count:
        lines.append(
            f"{unanswered_count} of the {len(extraction.answers)} answer headings in "
            "the source document are not followed by any answer text. These "
            "questions are asked by the paper but never answered, and they are "
            "listed here so the gap is explicit rather than implied."
        )
        lines.append("")
        for answer in extraction.answers:
            if not answer.body.strip():
                lines.append(f"- **Answer {answer.index}:** {answer.question}")
        lines.append("")
    else:
        lines.append("Every answer heading in the source document carries an answer.")
        lines.append("")
    return "\n".join(lines)


def write_payload(payload: SitePayload, app_data_dir: Path, report_path: Path) -> None:
    """Write the JSON payload and the Markdown report to disk."""

    app_data_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    _write_json(app_data_dir / "analysis.json", payload.analysis)
    _write_json(app_data_dir / "questions.json", payload.questions)
    _write_json(app_data_dir / "answers.json", payload.answers)
    report_path.write_text(payload.report, encoding="utf-8")


def _write_json(path: Path, data: object) -> None:
    """Write compact, deterministic JSON."""

    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
