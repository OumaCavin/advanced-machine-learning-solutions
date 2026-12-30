"""Classification layer: duplicates, near-duplicates, themes and retention.

The module turns a flat list of question strings into a fully audited
inventory. It implements:

* **Normalisation** - lower-casing, Markdown removal, punctuation stripping and
  removal of the leading exam marker ("7 / 15 ...") so that an exam-styled
  question compares equal to its canonical phrasing.
* **Exact duplicate detection** - equality of the normalised form.
* **Near-duplicate detection** - a similarity graph built from TF-IDF cosine
  similarity and the difflib ratio, then split into anchored clusters.
* **Thematic grouping** - keyword driven assignment to course themes.
* **Retention decisions** - one canonical question per cluster plus a
  recommendation for every other member.

Everything is deterministic: no randomness, no network access and no model
downloads. Running the pipeline twice on the same source produces byte
identical output.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher

__all__ = [
    "QuestionRecord",
    "DuplicateGroup",
    "ClassificationResult",
    "normalize",
    "cosine_similarity_matrix",
    "classify_questions",
    "assign_theme",
    "THEMES",
]


# ---------------------------------------------------------------------------
# Tunables
# ---------------------------------------------------------------------------

#: Cosine similarity at or above which two questions are considered a
#: near-duplicate pair. Validated against the source document.
NEAR_DUPLICATE_COSINE = 0.70

#: difflib ratio at or above which two questions are considered a
#: near-duplicate pair. This catches rewordings that share few tokens.
NEAR_DUPLICATE_SEQUENCE = 0.86

#: Leading exam markers such as "7 / 15 " or "Question 3 - ".
_EXAM_MARKER = re.compile(r"^\s*\d+\s*/\s*\d+\s*")
_QUESTION_MARKER = re.compile(r"^\s*(question|item|task)\s*\d+\s*[.):\-]?\s*", re.I)
_WHITESPACE = re.compile(r"\s+")
_NON_WORD = re.compile(r"[^a-z0-9\s]")
_STOPWORDS = frozenset(
    """
    a an the and or of to in on for with by from as at is are was were be been being
    do does did doing have has had having it its this that these those there here
    what which who whom whose when where why how can could should would will shall
    may might must if then than so such about into over under between during
    """.split()
)


# ---------------------------------------------------------------------------
# Themes
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class Theme:
    """A thematic group of questions with the keywords that select it."""

    key: str
    label: str
    description: str
    keywords: tuple[str, ...]


THEMES: tuple[Theme, ...] = (
    Theme(
        key="generative",
        label="Generative AI and Multimodal Learning",
        description="Text, image, audio and video generation with foundation models.",
        keywords=(
            "generative ai", "generative model", "text-to-image", "text-to-speech",
            "text-to-code", "image-to", "multimodal", "diffusion", "gan",
            "transformer", "large language model", "llm", "prompt", "music",
            "video", "audio", "speech", "joke", "comedian", "artist", "style",
            "mimic", "mimicking", "content creation", "mixed input",
            "low-resolution", "background removal", "sculpture", "3d art",
            "generate images", "generate text", "generate video", "generate music",
            "generate a", "generate an", "create content", "creative",
            "pattern learning", "improve the quality", "speech quality",
            "spoken", "image and text", "text and images", "musical",
            "summarize", "perform tasks", "generating code", "code from text",
            "videos", "lyrics", "melodies", "painting", "backgrounds", "mixed output",
            "cover band", "product photo",
        ),
    ),
    Theme(
        key="reinforcement",
        label="Reinforcement Learning and Control",
        description="Policies, Q-learning, exploration-exploitation and planning.",
        keywords=(
            "reinforcement learning", "reinforcement", "q-learning", "q learning",
            "q-value", "q-values", "td learning", "temporal difference", "policy",
            "reward", "penalty", "exploration", "exploitation", "markov",
            "bandit", "alphago", "utility function", "discount factor",
            "sample efficiency", "sparse reward", "model-based", "model-free",
            "adaptive dynamic programming", "prioritized sweeping", "adp",
            "active learning", "function approximation", "rl",
            "game strategy", "local optima", "state space", "state-action",
            "unknown environment", "fitness function", "genetic algorithm",
            "mutation", "crossover", "cross-over", "sweeping",
        ),
    ),
    Theme(
        key="clustering",
        label="Unsupervised Learning and Clustering",
        description="k-means, k-medoids, hierarchical and density-based clustering.",
        keywords=(
            "clustering", "cluster", "k-means", "kmeans", "k-medoids", "kmedoids",
            "hierarchical", "dbscan", "density-based", "silhouette", "centroid",
            "medoid", "elbow method", "partitioning", "agglomerative",
            "arbitrary-shaped", "grouping similar", "unsupervised",
            "seasons", "temperature", "k-modes", "k-prototypes", "mixed data",
            "clara", "clarans", "pam",
        ),
    ),
    Theme(
        key="evaluation",
        label="Model Evaluation and Metrics",
        description="ROC, AUC, precision, recall, F1 and cost-sensitive evaluation.",
        keywords=(
            "roc", "auc", "precision", "recall", "f1", "accuracy", "evaluate",
            "evaluation metric", "cost-sensitive", "cost matrix", "cost-benefit",
            "cost of a false", "true positive", "false positive",
            "false negative", "true negative", "cross-validation", "validation",
            "ranking probability", "log loss", "squared loss", "confusion matrix",
            "threshold", "inter-rater agreement", "gold label", "jaccard",
            "simple matching",
        ),
    ),
    Theme(
        key="classification",
        label="Classification and Decision Boundaries",
        description="Binary, multiclass and multi-label classification with imbalance.",
        keywords=(
            "classification", "multiclass", "multi-class", "multi-label",
            "decision boundary", "spam", "logistic regression", "imbalanced",
            "imbalance", "upweighting", "minority class", "class imbalance",
            "one-vs-rest", "sequential splitting", "ovr", "sigmoid function",
            "class probability", "winner class", "multiple digits",
            "which class", "multiple classes", "belongs to multiple",
            "sequential binary splitting", "cats and dogs", "binary splitting",
        ),
    ),
    Theme(
        key="regression",
        label="Supervised Learning and Regression",
        description="Linear regression, model fitting and continuous prediction.",
        keywords=(
            "linear regression", "regression", "house price", "home price",
            "property value", "gradient descent", "learning rate", "batch size",
            "epoch", "loss function", "slope", "intercept", "least squares",
            "prediction error", "linear model", "feature cross", "numeric",
            "mortgage", "interest rate", "construction cost", "price prediction",
        ),
    ),
    Theme(
        key="bias-fairness",
        label="Bias, Variance and Fairness",
        description="Prediction bias, variance and fairness concerns.",
        keywords=(
            "bias", "biased", "fairness", "discrimination", "variance",
            "insufficient feature", "insufficient data", "feature diversity",
            "insufficient",
            "feature selection", "predictive power", "causal relationship",
        ),
    ),
    Theme(
        key="data-prep",
        label="Data Preparation and Quality",
        description="Missing values, outliers, sampling, encoding and feature engineering.",
        keywords=(
            "missing value", "imputation", "outlier", "percentile", "iqr",
            "z-score", "standardization", "scaling", "normalisation",
            "normalization", "sampling", "biased sampling", "noise",
            "feature engineering", "one-hot", "binning", "data quality",
            "data preprocessing", "feature extraction", "encoding",
            "hashing trick", "categorical", "postal code", "zip code",
            "data labeling", "labeling", "proxy label", "direct label",
            "sparse feature", "data visualization", "anomalies", "imputing",
            "deleting", "binary string", "floating-point", "convert strings",
            "cartesian", "hashing", "dimensionality reduction", "oov",
            "buckets", "categorical encoding",
        ),
    ),
    Theme(
        key="mlops",
        label="Model Deployment and Lifecycle",
        description="Training pipelines, reproducibility, monitoring and deployment.",
        keywords=(
            "pipeline", "deployment", "deploy", "production", "monitoring",
            "reproducib", "version control", "ci/cd", "continuous integration",
            "model drift", "retraining", "mlops", "training pipeline",
            "training data", "data diversity",
        ),
    ),
    Theme(
        key="deep-learning",
        label="Neural Networks and Representation Learning",
        description="Perceptrons, activations, embeddings and regularisation.",
        keywords=(
            "neural network", "perceptron", "backpropagation", "activation",
            "hidden layer", "embedding", "deep learning", "cnn", "rnn",
            "regularization", "regularisation", "overfitting", "dropout",
            "weight decay", "feature vector", "weights and bias",
            "weights and biases", "model parameter", "hyperparameter",
            "one-hot encoding", "nonlinearit", "non-linear", "sigmoid",
            "loss", "high-dimensional", "complex model", "polynomial transform",
        ),
    ),
    Theme(
        key="ml-paradigms",
        label="ML Paradigms and Problem Framing",
        description="Foundations of supervised, unsupervised and reinforcement learning.",
        keywords=(
            "supervised learning", "unsupervised learning", "reinforcement learning",
            "categories of machine learning", "ml approach", "machine learning approach",
            "traditional approach", "predict rainfall", "paradigm", "ml system",
        ),
    ),
    Theme(
        key="problem-solving",
        label="Applied Problem Solving and Case Studies",
        description="Scenario-based questions spanning healthcare and industry domains.",
        keywords=(
            "real estate", "ecommerce", "e-commerce", "robot", "walk",
            "healthcare", "patient", "medical", "traffic", "weather",
            "smartphone", "travel time", "document", "example of",
            "real-world example", "occam", "business", "product photo",
        ),
    ),
)

_GENERAL_THEME = Theme(
    key="general",
    label="General Machine Learning Concepts",
    description="Cross-cutting concepts that do not belong to a single theme.",
    keywords=(),
)

_THEME_BY_KEY: dict[str, Theme] = {theme.key: theme for theme in THEMES}

#: Questions that contrast learning paradigms span several themes and must not
#: be claimed by whichever theme happens to be listed first.
_COMPARATIVE_RULES: tuple[tuple[str, ...], ...] = (
    ("supervised", "unsupervised"),
    ("supervised", "reinforcement"),
    ("unsupervised", "reinforcement"),
    ("categories of machine learning",),
)

#: Keywords whose plural is not formed by simply appending "s".
_IRREGULAR_PLURALS: dict[str, str] = {
    "penalty": r"penalt(?:y|ies)",
    "policy": r"polic(?:y|ies)",
    "accuracy": r"accurac(?:y|ies)",
    "ability": r"abilit(?:y|ies)",
    "strategy": r"strateg(?:y|ies)",
    "category": r"categor(?:y|ies)",
    "class": r"class(?:es)?",
    "bias": r"bias(?:es)?",
    "loss": r"loss(?:es)?",
    "cross": r"cross(?:es)?",
    "analysis": r"analys(?:is|es)",
}


def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    """Build a word-boundary matcher that also accepts plural inflections.

    Without this, a keyword such as "reward" would never match the plural
    "rewards" that most questions actually use.
    """

    if keyword in _IRREGULAR_PLURALS:
        stem = _IRREGULAR_PLURALS[keyword]
        body = f"(?:{stem})"
    elif keyword.endswith(("s", "x", "z", "ch", "sh")):
        body = f"(?:{re.escape(keyword)}|{re.escape(keyword)}es)"
    else:
        body = f"(?:{re.escape(keyword)}|{re.escape(keyword)}s)"
    return re.compile(r"\b" + body + r"\b")


#: Pre-compiled word-boundary matchers so the hot path stays cheap.
_KEYWORD_CACHE: dict[str, dict[str, re.Pattern[str]]] = {
    theme.key: {
        keyword: _keyword_pattern(keyword) for keyword in theme.keywords
    }
    for theme in THEMES
}


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class QuestionRecord:
    """The audited record for one question in the source document."""

    id: int
    text: str
    normalized: str
    theme: str
    theme_label: str
    classification: str
    group_id: int
    canonical_id: int
    similarity: float
    recommendation: str
    rationale: str
    answer_id: int | None = None
    is_exam_variant: bool = False


@dataclass(slots=True)
class DuplicateGroup:
    """A cluster of questions that ask essentially the same thing."""

    group_id: int
    canonical_id: int
    canonical_text: str
    members: list[int] = field(default_factory=list)
    exact_members: list[int] = field(default_factory=list)
    near_members: list[int] = field(default_factory=list)
    max_similarity: float = 0.0


@dataclass(slots=True)
class ClassificationResult:
    """The complete outcome of the classification pass."""

    records: list[QuestionRecord]
    groups: list[DuplicateGroup]
    theme_counts: dict[str, int]
    thresholds: dict[str, float]


# ---------------------------------------------------------------------------
# Normalisation and similarity
# ---------------------------------------------------------------------------

def normalize(text: str) -> str:
    """Reduce a question to a comparable token string.

    Removes Markdown emphasis, exam markers ("7 / 15 ..."), punctuation and
    stop words, then collapses whitespace. Two questions that carry the same
    meaning produce the same normalised string.
    """

    text = text.replace("**", "").replace("*", "")
    text = _EXAM_MARKER.sub("", text)
    text = _QUESTION_MARKER.sub("", text)
    text = text.lower()
    text = _NON_WORD.sub(" ", text)
    tokens = [
        token
        for token in _WHITESPACE.split(text)
        if token and token not in _STOPWORDS
    ]
    return " ".join(tokens)


def _tokenise(normalized: str) -> list[str]:
    return normalized.split()


def _term_frequencies(documents: list[list[str]]) -> list[Counter[str]]:
    return [Counter(document) for document in documents]


def _inverse_document_frequency(documents: list[list[str]]) -> dict[str, float]:
    total = len(documents)
    document_frequency: Counter[str] = Counter()
    for document in documents:
        for term in set(document):
            document_frequency[term] += 1
    return {
        term: math.log((total + 1) / (frequency + 1)) + 1.0
        for term, frequency in document_frequency.items()
    }


def cosine_similarity_matrix(documents: list[list[str]]) -> list[list[float]]:
    """Compute the pairwise cosine similarity of TF-IDF vectors.

    Parameters
    ----------
    documents:
        Pre-tokenised documents, one list of terms per document.

    Returns
    -------
    list of list of float
        A symmetric matrix where entry ``[i][j]`` is the cosine similarity
        between documents ``i`` and ``j``.
    """

    if not documents:
        return []

    frequencies = _term_frequencies(documents)
    idf = _inverse_document_frequency(documents)

    vectors: list[dict[str, float]] = []
    for document in frequencies:
        vector: dict[str, float] = {}
        for term, count in document.items():
            vector[term] = (1.0 + math.log(count)) * idf.get(term, 1.0)
        vectors.append(vector)

    norms = [
        math.sqrt(sum(value * value for value in vector.values()))
        for vector in vectors
    ]
    size = len(documents)
    matrix = [[0.0] * size for _ in range(size)]
    for i in range(size):
        matrix[i][i] = 1.0
        for j in range(i + 1, size):
            left, right = vectors[i], vectors[j]
            if len(left) > len(right):
                left, right = right, left
            shared = set(left) & set(right)
            if not shared:
                continue
            dot = sum(left[term] * right[term] for term in shared)
            if norms[i] and norms[j]:
                score = dot / (norms[i] * norms[j])
            else:
                score = 0.0
            matrix[i][j] = matrix[j][i] = score
    return matrix


# ---------------------------------------------------------------------------
# Theme assignment
# ---------------------------------------------------------------------------

def assign_theme(text: str) -> Theme:
    """Assign a question to the most specific theme that matches it.

    Two mechanisms drive the assignment:

    1. *Comparative paradigm rules* catch questions that contrast learning
       paradigms, such as "How do supervised, unsupervised and reinforcement
       learning differ?". These span several themes and must not be claimed
       by whichever theme happens to be listed first.
    2. *Ordered keyword matching* over THEMES. Themes are ordered from most
       specific to most general, and keywords match on word boundaries so that
       short tokens such as "rl" or "gan" cannot fire inside unrelated words.
    """

    lowered = text.lower()

    for rule in _COMPARATIVE_RULES:
        if all(term in lowered for term in rule):
            return _THEME_BY_KEY["ml-paradigms"]

    for theme in THEMES:
        for keyword in theme.keywords:
            if _KEYWORD_CACHE[theme.key][keyword].search(lowered):
                return theme
    return _GENERAL_THEME


# ---------------------------------------------------------------------------
# Clustering
# ---------------------------------------------------------------------------

def _canonical_key(
    text: str, normalized: str, is_exam_variant: bool, index: int
) -> tuple[int, int, int]:
    """Sort key that elects the canonical member of a cluster.

    The rules are applied in order of importance:

    1. A question that is really a question beats one that is not.
    2. An exam-numbered restatement is demoted: the plain phrasing that
       appeared earlier in the document is the one worth keeping.
    3. Among equals, the earliest occurrence wins. In an examination paper
       the first occurrence is the original item and later phrasings are
       restatements of it, so "retain the first, fold the rest in" is the
       convention a marker would follow.
    """

    return (
        0 if "?" in text else 1,
        1 if is_exam_variant else 0,
        index,
    )


def classify_questions(
    questions: list[str],
    *,
    cosine_threshold: float = NEAR_DUPLICATE_COSINE,
    sequence_threshold: float = NEAR_DUPLICATE_SEQUENCE,
) -> ClassificationResult:
    """Classify questions into unique, duplicate and near-duplicate buckets.

    Parameters
    ----------
    questions:
        The questions in document order.
    cosine_threshold:
        Minimum TF-IDF cosine similarity for a near-duplicate pair.
    sequence_threshold:
        Minimum difflib ratio for a near-duplicate pair.

    Returns
    -------
    ClassificationResult
        The audited records, the clusters and the aggregate theme counts.
    """

    total = len(questions)
    normalized = [normalize(question) for question in questions]
    documents = [_tokenise(text) for text in normalized]
    similarity_matrix = cosine_similarity_matrix(documents)

    def _evaluate(left: int, right: int) -> tuple[bool, float]:
        """Return whether two questions match, and the similarity score."""

        if normalized[left] == normalized[right]:
            return True, 1.0
        cosine = similarity_matrix[left][right]
        sequence = SequenceMatcher(None, normalized[left], normalized[right]).ratio()
        matched = cosine >= cosine_threshold or sequence >= sequence_threshold
        return matched, max(cosine, sequence)

    # Canonical-anchored clustering.
    #
    # Each question is compared against the canonical representative of every
    # cluster formed so far, never against every member. Comparing against all
    # members lets two unrelated questions be pulled into one cluster through a
    # chain of intermediate matches (single-linkage chaining), which produced
    # clusters that mixed unrelated topics.
    #
    # Anchoring on the canonical guarantees the property the audit depends on:
    # every non-canonical member is genuinely similar to the question it is
    # reported against.
    cluster_canonicals: list[int] = []
    cluster_members: dict[int, list[int]] = {}

    for index in range(total):
        best_canonical: int | None = None
        best_score = -1.0
        for canonical in cluster_canonicals:
            matched, score = _evaluate(index, canonical)
            if matched and score > best_score:
                best_score = score
                best_canonical = canonical
        if best_canonical is None:
            cluster_canonicals.append(index)
            cluster_members[index] = [index]
        else:
            cluster_members[best_canonical].append(index)

    # Re-elect the canonical of each cluster: prefer the clearest, most
    # self-contained wording over mere document order. Any member that no
    # longer clears the threshold against the new canonical is ejected and
    # forms a cluster of its own.
    settled: list[list[int]] = []
    for members in cluster_members.values():
        if len(members) == 1:
            settled.append(members)
            continue
        elected = min(
            members,
            key=lambda index: _canonical_key(
                questions[index],
                normalized[index],
                bool(_EXAM_MARKER.match(questions[index])),
                index,
            ),
        )
        kept = [
            index
            for index in members
            if index == elected or _evaluate(index, elected)[0]
        ]
        ejected = [index for index in members if index not in kept]
        settled.append(kept)
        for index in ejected:
            settled.append([index])

    # Order clusters by their first member so group ids follow document order.
    ordered_clusters = sorted(settled, key=lambda members: min(members))

    records: list[QuestionRecord] = []
    groups: list[DuplicateGroup] = []

    for group_id, members in enumerate(ordered_clusters, start=1):
        is_exam_variant = {
            index: bool(_EXAM_MARKER.match(questions[index])) for index in members
        }
        canonical_index = min(
            members,
            key=lambda index: _canonical_key(
                questions[index], normalized[index], is_exam_variant[index], index
            ),
        )
        canonical_normalized = normalized[canonical_index]
        canonical_text = questions[canonical_index]

        exact_members: list[int] = []
        near_members: list[int] = []
        similarities: dict[int, float] = {}

        for index in members:
            if index == canonical_index:
                similarities[index] = 1.0
                continue
            if normalized[index] == canonical_normalized:
                exact_members.append(index)
                similarities[index] = 1.0
            else:
                cosine = similarity_matrix[canonical_index][index]
                sequence = SequenceMatcher(
                    None, canonical_normalized, normalized[index]
                ).ratio()
                similarities[index] = max(cosine, sequence)
                near_members.append(index)

        for index in members:
            if index == canonical_index:
                classification = "unique"
                recommendation = "retain"
                rationale = (
                    "Canonical representative of its cluster; no equivalent "
                    "question found in the source document."
                )
                if len(members) > 1:
                    rationale = (
                        f"Canonical representative of its cluster; the earliest "
                        f"plain phrasing is kept and the other "
                        f"{len(members) - 1} equivalent question(s) fold into it."
                    )
            elif normalized[index] == canonical_normalized:
                classification = "duplicate"
                recommendation = "merge"
                rationale = (
                    f"Identical wording to Q{canonical_index + 1}; merge into the "
                    "canonical question to avoid repeating the same assessment item."
                )
            else:
                classification = "near-duplicate"
                recommendation = "consolidate"
                rationale = (
                    f"Reworded variant of Q{canonical_index + 1} "
                    f"({similarities[index] * 100:.1f}% similar); consolidate with the "
                    "canonical question and keep the more comprehensive wording."
                )

            theme = assign_theme(questions[index])
            records.append(
                QuestionRecord(
                    id=index + 1,
                    text=questions[index],
                    normalized=normalized[index],
                    theme=theme.key,
                    theme_label=theme.label,
                    classification=classification,
                    group_id=group_id,
                    canonical_id=canonical_index + 1,
                    similarity=round(similarities[index], 4),
                    recommendation=recommendation,
                    rationale=rationale,
                    is_exam_variant=is_exam_variant[index],
                )
            )

        if len(members) > 1:
            groups.append(
                DuplicateGroup(
                    group_id=group_id,
                    canonical_id=canonical_index + 1,
                    canonical_text=canonical_text,
                    members=[index + 1 for index in members],
                    exact_members=[index + 1 for index in exact_members],
                    near_members=[index + 1 for index in near_members],
                    max_similarity=round(max(similarities.values()), 4),
                )
            )

    # Emit the records in document order so that record index and question id
    # always agree. Consumers rely on this alignment.
    records.sort(key=lambda record: record.id)

    theme_counts: dict[str, int] = defaultdict(int)
    for record in records:
        theme_counts[record.theme] += 1

    return ClassificationResult(
        records=records,
        groups=groups,
        theme_counts=dict(sorted(theme_counts.items(), key=lambda item: -item[1])),
        thresholds={
            "cosine": cosine_threshold,
            "sequence": sequence_threshold,
        },
    )
