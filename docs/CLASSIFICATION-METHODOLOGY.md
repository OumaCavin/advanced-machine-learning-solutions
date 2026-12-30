# Classification methodology

This note describes exactly how the question set is classified, why each step
exists, and where the method stops being reliable.

## 1. Why classification is needed at all

The source document for SDS 6217 contains **530 literal question marks** across
**508 distinct question sentences**. The difference is instructive: 22
paragraphs carry more than one question mark, and 24 questions appear in an
exam-numbered form such as `7 / 15 When a dataset is imbalanced ...` in
addition to their plain phrasing.

Some of those overlaps are verbatim repeats. Others are genuine rewordings. A
marker reading the paper needs to know which questions a candidate can
actually be asked, and a student revising needs to know which questions are
worth memorising once rather than six times.

## 2. Step 1 - Normalisation

Each question is reduced to a canonical token string:

1. Markdown emphasis markers are removed.
2. A leading exam marker is stripped, matching `7 / 15`, `3 / 10` and similar
   numeric prefixes.
3. A leading `Question 3 -` style marker is stripped.
4. The text is lower-cased.
5. Punctuation is replaced with spaces.
6. Stop words are removed.
7. Whitespace is collapsed.

The exam marker step matters. Without it, `7 / 15 When a dataset is
imbalanced, what does upweighting involve?` and `When a dataset is imbalanced,
what does upweighting involve?` would look like two different questions when
they are the same item.

## 3. Step 2 - Exact matching

Two questions with an identical normalised form are **exact duplicates**. This
catches the verbatim repeats that appear where the paper restates an item in
the numbered exam section.

## 4. Step 3 - Fuzzy matching

Remaining pairs are scored with two independent signals.

### TF-IDF cosine similarity

Every normalised question is turned into a TF-IDF vector over the vocabulary of
the corpus, with sub-linear term frequency and smoothed inverse document
frequency. The cosine similarity of two vectors is their similarity.

This signal is strong when two questions share the same content words. It is
weak when a rephrasing replaces the key terms.

### difflib character ratio

The `difflib.SequenceMatcher` ratio compares the two normalised strings
character by character. This signal is strong when a rephrasing keeps the same
words in a different order, and it is insensitive to shared vocabulary
synonyms.

### The combination

A pair qualifies as a near-duplicate when **either** signal clears its
threshold:

| Signal | Threshold | Rationale |
| --- | --- | --- |
| TF-IDF cosine | `0.70` | Tuned against the corpus; below this the shared vocabulary no longer indicates the same assessment item |
| difflib ratio | `0.86` | Higher, because character similarity is generous with short strings |

Using two signals with different failure modes is what makes the near
duplicate detection trustworthy. Neither alone is.

## 5. Step 4 - Canonical-anchored clustering

The obvious approach is to build a similarity graph and take its connected
components. That approach was implemented first and **rejected**: with
single-linkage, an unrelated question can be pulled into a cluster through a
chain of intermediate matches. In testing this produced clusters that mixed
reinforcement learning questions with clustering questions, because a shared
word such as *model* formed a bridge.

Instead, each question is compared **only against the canonical
representative of an existing cluster**:

```text
for each question in document order:
    best = the cluster whose canonical matches it most strongly
    if best clears the threshold:  join best
    else:                          open a new cluster
```

This guarantees the property the audit depends on: **every non-canonical
member is genuinely similar to the question it is reported against**. There is
no transitive path between two questions that are not themselves similar.

## 6. Step 5 - Canonical election

After clustering, the canonical of each cluster is re-elected with these rules,
applied in order:

1. The text must actually be a question.
2. An exam-numbered restatement is always demoted in favour of the plain
   phrasing, even when it appears earlier in the document.
3. Among equals, the earliest occurrence wins.

The reasoning for rule three is that in an examination paper the first
occurrence is the original item and later phrasings are restatements of it, so
*retain the first, fold the rest in* is the convention a marker would follow.

Any member that no longer clears the threshold against the newly elected
canonical is ejected into a cluster of its own.

## 7. Step 6 - Thematic grouping

Each question is assigned to exactly one of twelve themes. Two mechanisms drive
the assignment:

* **Comparative paradigm rules** catch questions that contrast learning
  paradigms, such as *How do supervised, unsupervised and reinforcement
  learning differ?*. These span several themes and must not be claimed by
  whichever theme happens to be listed first.
* **Ordered keyword matching** over the theme list, ordered from most specific
  to most general. Keywords match on word boundaries, and plural inflections
  are accepted, so *reward* matches *rewards* and *rl* does not fire inside
  *world*.

The result is complete coverage: **all 508 questions are placed**, and the
general bucket is empty.

## 8. Step 7 - Retention decisions

| Decision | Meaning | Count |
| --- | --- | --- |
| **Retain** | The canonical question of its cluster | 435 |
| **Merge** | Identical wording to the canonical; fold in | 37 |
| **Consolidate** | A reworded equivalent; fold in and keep the fuller phrasing | 36 |

Every record carries a written rationale naming the question it should be
folded into, so the decision can be reviewed rather than taken on trust.

A pruned set of **435** questions therefore covers every concept in the
source document without repeating an assessment item.

## 9. Coverage gap

Twenty-nine of the 484 answer headings in the source document are not
followed by any answer text. These are questions the paper asks and never
answers. They are counted in the payload, listed in the audit report, marked
in the answer library and filterable in the interface, so the gap stays
explicit instead of being silently absorbed.

## 10. Answer matching

Answers are matched to questions in two stages:

1. **By heading** - the normalised answer heading is matched against the
   normalised question. This is an exact match and the confidence is reported
   as `1.00`.
2. **By similarity** - a question with no exact heading match, such as an
   exam-styled variant, is matched against the closest answer by token-set
   Jaccard similarity. The confidence is reported, and the interface labels
   the link as a similarity match rather than an exact one.

## 11. Stated limitations

* The thresholds are tuned to this corpus. A different question set needs them
  re-validated against a labelled sample before they can be trusted.
* Theme assignment is keyword driven. A question that discusses two themes
  equally is filed under the more specific one, which is a defensible choice
  but not the only one.
* The classification is lexical, not semantic. Two questions that ask the same
  thing using entirely different vocabulary will not be detected as
  equivalent.
* Answers were extracted from the source document as text. Inline formulas
  that were stored as Office drawing objects do not survive that extraction,
  which is visible as gaps in a handful of answers.
* The similarity scores are a ranking aid for a reviewer, not a probability.
  A score of 0.72 means the two strings are more alike than the threshold
  requires, not that there is a 72% chance they are the same question.

## 12. Reproducibility

The pipeline is deterministic. The same source document always produces the
same payload, and `tools/check_drift.py` verifies that the committed artefacts
still match a fresh run. There is no randomness, no network access and no
model download anywhere in the classification path.