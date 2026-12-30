"""Tests for the classification layer."""

from __future__ import annotations

from pipeline.classify import (
    NEAR_DUPLICATE_COSINE,
    NEAR_DUPLICATE_SEQUENCE,
    assign_theme,
    classify_questions,
    cosine_similarity_matrix,
    normalize,
)

CORPUS = [
    "How does supervised learning differ from unsupervised learning?",
    "How does supervised learning differ from unsupervised learning?",
    "How does supervised learning differ from unsupervised learning methods?",
    "How do k-means and k-medoids differ in handling outliers?",
    "What is the ROC AUC curve used for in model evaluation?",
    "How can reinforcement learning help robots learn to walk?",
    "7 / 15 When a dataset is imbalanced, what does upweighting the minority class involve?",
    "Can a dataset be imbalanced, and what does upweighting the minority class involve?",
]


def test_normalisation_strips_markers_and_stop_words() -> None:
    """The exam marker, punctuation and stop words are removed."""

    normalized = normalize("**How does the model work?**")
    assert "the" not in normalized.split()
    assert "*" not in normalized
    assert "model work" in normalized


def test_normalisation_removes_exam_markers() -> None:
    """An exam-styled question normalises like its canonical phrasing."""

    exam = normalize("7 / 15 When a dataset is imbalanced, what does upweighting involve?")
    plain = normalize("When a dataset is imbalanced, what does upweighting involve?")
    assert exam == plain


def test_cosine_matrix_is_symmetric_and_normalised() -> None:
    """The similarity matrix is symmetric with a unit diagonal."""

    documents = [normalize(text).split() for text in CORPUS]
    matrix = cosine_similarity_matrix(documents)
    assert len(matrix) == len(CORPUS)
    for index in range(len(CORPUS)):
        assert abs(matrix[index][index] - 1.0) < 1e-9
        for other in range(len(CORPUS)):
            assert abs(matrix[index][other] - matrix[other][index]) < 1e-9


def test_exact_duplicates_are_detected() -> None:
    """Identical wording is classified as a duplicate."""

    result = classify_questions(CORPUS)
    by_id = {record.id: record for record in result.records}
    assert by_id[1].classification == "unique"
    assert by_id[2].classification == "duplicate"
    assert by_id[2].canonical_id == 1


def test_near_duplicates_are_detected() -> None:
    """A reworded equivalent is classified as a near-duplicate."""

    result = classify_questions(CORPUS)
    by_id = {record.id: record for record in result.records}
    assert by_id[3].classification == "near-duplicate"
    assert by_id[3].canonical_id == 1


def test_unrelated_questions_stay_separate() -> None:
    """Questions about different topics are never merged into one cluster."""

    result = classify_questions(CORPUS)
    by_id = {record.id: record for record in result.records}

    # The k-means and the ROC questions have no equivalent, so each must be
    # the sole member of its own cluster.
    assert by_id[4].group_id != by_id[5].group_id
    assert by_id[4].classification == "unique"
    assert by_id[5].classification == "unique"
    for record in result.records:
        if record.id in {4, 5}:
            members = [
                other.id for other in result.records
                if other.group_id == record.group_id
            ]
            assert members == [record.id]


def test_canonical_is_the_earliest_plain_phrasing() -> None:
    """The first plain phrasing in the document becomes the canonical."""

    result = classify_questions(CORPUS)
    by_id = {record.id: record for record in result.records}
    assert by_id[1].classification == "unique"
    assert by_id[1].canonical_id == 1
    assert by_id[2].canonical_id == 1
    assert by_id[3].canonical_id == 1


def test_exam_variant_is_never_the_canonical() -> None:
    """An exam-numbered restatement never becomes the retained question.

    The plain phrasing is retained even though the exam-numbered variant
    appears first in the document.
    """

    result = classify_questions(CORPUS)
    by_id = {record.id: record for record in result.records}
    exam = by_id[7]
    assert exam.is_exam_variant
    assert exam.canonical_id == 8
    assert by_id[8].classification == "unique"
    assert by_id[8].is_exam_variant is False


def test_records_are_in_document_order() -> None:
    """Record identifiers always align with the document position."""

    result = classify_questions(CORPUS)
    assert [record.id for record in result.records] == list(range(1, len(CORPUS) + 1))


def test_every_question_receives_a_decision() -> None:
    """No question is left without a retention recommendation."""

    result = classify_questions(CORPUS)
    assert all(
        record.recommendation in {"retain", "merge", "consolidate"}
        for record in result.records
    )
    assert all(record.rationale for record in result.records)


def test_members_are_similar_to_their_canonical() -> None:
    """Every clustered member clears a threshold against its own canonical."""

    result = classify_questions(CORPUS)
    for group in result.groups:
        for member in group.members:
            if member == group.canonical_id:
                continue
            record = next(r for r in result.records if r.id == member)
            assert record.similarity >= min(NEAR_DUPLICATE_COSINE, NEAR_DUPLICATE_SEQUENCE)


def test_theme_assignment_is_total() -> None:
    """Every question is assigned to a theme."""

    for text in CORPUS:
        theme = assign_theme(text)
        assert theme.key
        assert theme.label


def test_comparative_paradigm_questions_land_in_the_paradigm_theme() -> None:
    """Questions contrasting paradigms are not claimed by a single paradigm."""

    theme = assign_theme(
        "How do supervised, unsupervised, and reinforcement learning methods differ?"
    )
    assert theme.key == "ml-paradigms"
