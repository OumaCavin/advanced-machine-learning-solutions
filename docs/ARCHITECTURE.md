# Architecture

This document describes how the SDS 6217 Question Atlas is put together. Every
diagram here is authored in Mermaid; the same sources live in `diagrams/` as
pure `.mmd` files and are rendered to SVG at build time.

## 1. The shape of the system

The platform has two halves that never talk to each other at runtime.

* An **offline pipeline** reads the source document and writes static files.
* A **static web application** reads those static files and renders them.

There is no server, no database and no API. The front end fetches three JSON
documents that are committed to the repository, which is what makes the whole
thing reproducible and trivially deployable.

```mermaid
flowchart TB
    subgraph Source["Source Layer"]
        DOCX["Source Word document<br/>question set and answers"]
        RAW["Extracted markdown<br/>data/raw/"]
    end

    subgraph Pipeline["Offline Pipeline - Python 3.11"]
        SAN["sanitize_docx<br/>Latin typeface aliases"]
        EXT["extract<br/>questions, answers, question marks"]
        CLS["classify<br/>duplicates, themes, decisions"]
        BUILD["build_site<br/>JSON payload"]
        DIAG["render_diagrams<br/>mermaid to SVG"]
    end

    subgraph Artifact["Committed Artefacts"]
        JSON["app/data/*.json"]
        SVG["app/assets/img/diagrams/*.svg"]
        REPORT["reports/question-analysis.md"]
    end

    subgraph Web["Static Web Application"]
        HTML["index.html"]
        CSS["assets/css/styles.css"]
        JS["assets/js/app.js"]
        DATA["Fetched JSON payloads"]
    end

    subgraph Hosting["Hosting"]
        PAGES["GitHub Pages<br/>via GitHub Actions"]
    end

    DOCX --> SAN
    SAN --> RAW
    SAN --> EXT
    RAW --> EXT
    EXT --> CLS
    CLS --> BUILD
    BUILD --> JSON
    BUILD --> REPORT
    DIAG --> SVG
    HTML --> CSS
    HTML --> JS
    JS --> DATA
    JSON --> DATA
    SVG --> HTML
    DATA --> PAGES
    HTML --> PAGES

    classDef source fill:#dbeafe,stroke:#3b82f6,color:#1e3a8a
    classDef proc fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95
    classDef art fill:#d1fae5,stroke:#10b981,color:#065f46
    classDef web fill:#fef3c7,stroke:#f59e0b,color:#78350f
    classDef host fill:#ffe4e6,stroke:#f43f5e,color:#881337
    class DOCX,RAW source
    class SAN,EXT,CLS,BUILD,DIAG proc
    class JSON,SVG,REPORT art
    class HTML,CSS,JS,DATA web
    class PAGES host
```

## 2. Data flow

```mermaid
flowchart LR
    DOC["Source document<br/>3309 paragraphs, 4 tables"] --> P1["Read paragraphs and table cells"]
    P1 --> P2["Count literal question marks<br/>530 characters"]
    P1 --> P3["Collect paragraphs ending in a<br/>question mark - 508 questions"]
    RAW["Answers markdown<br/>6574 lines"] --> P4["Split on fully bolded<br/>question headings - 484 answers"]
    P3 --> P5["Normalise every question"]
    P4 --> P5
    P5 --> P6["Exact match on normalised form"]
    P6 --> P7["TF-IDF cosine similarity"]
    P6 --> P8["difflib character ratio"]
    P7 --> P9["Anchor clusters on canonical"]
    P8 --> P9
    P9 --> P10["Elect canonical, eject weak members"]
    P10 --> P11["Assign theme, write decision"]
    P11 --> P12["Match each question to an answer"]
    P12 --> OUT1["app/data/questions.json"]
    P12 --> OUT2["app/data/analysis.json"]
    P12 --> OUT3["app/data/answers.json"]
    P12 --> OUT4["reports/question-analysis.md"]

    classDef step fill:#eef2ff,stroke:#6366f1,color:#312e81
    classDef out fill:#ecfdf5,stroke:#10b981,color:#064e3b
    class P1,P2,P3,P4,P5,P6,P7,P8,P9,P10,P11,P12 step
    class OUT1,OUT2,OUT3,OUT4 out
```

### Artefact sizes

| Artefact | Purpose | Size |
| --- | --- | --- |
| `app/data/analysis.json` | Headline statistics, theme breakdown, clusters, unanswered list | ~26 KB |
| `app/data/questions.json` | The full inventory of 508 questions | ~270 KB |
| `app/data/answers.json` | 484 answers with pre-rendered HTML | ~800 KB |
| `reports/question-analysis.md` | The human readable audit | ~22 KB |

`analysis.json` and `questions.json` are loaded on first paint. `answers.json`
is loaded lazily when the answer section first scrolls into view, which keeps
the initial payload under 300 KB.

## 3. The classification engine

```mermaid
flowchart TB
    START(["Question text"]) --> NORM["Normalise<br/>lowercase, strip Markdown and punctuation,<br/>remove exam marker, drop stop words"]
    NORM --> EXACT{"Normalised form<br/>already seen?"}
    EXACT -->|"yes"| DUP["Classification: Duplicate"]
    EXACT -->|"no"| SIM{"Cosine or ratio<br/>clears threshold?"}
    SIM -->|"no"| UNIQ["Classification: Unique"]
    SIM -->|"yes"| NEAR["Classification: Near-duplicate"]
    DUP --> DEC
    NEAR --> DEC
    UNIQ --> DEC

    subgraph ANCHOR["Canonical-anchored clustering"]
        A1["Compare against cluster canonicals"] --> A2["Best match above threshold"]
        A2 --> A3["Join that cluster"]
        A3 --> A4["Otherwise start a new cluster"]
    end

    SIM -.-> A1

    DEC["Retention decision"] --> DEC1["Retain<br/>canonical of the cluster"]
    DEC --> DEC2["Merge<br/>identical wording"]
    DEC --> DEC3["Consolidate<br/>reworded variant"]

    RATIONALE["Written rationale naming<br/>the target question"] --> DEC

    classDef good fill:#d1fae5,stroke:#10b981,color:#065f46
    classDef warn fill:#fef3c7,stroke:#f59e0b,color:#78350f
    classDef bad fill:#ffe4e6,stroke:#f43f5e,color:#881337
    classDef neutral fill:#e2e8f0,stroke:#64748b,color:#1e293b
    class UNIQ,DEC1 good
    class NEAR,DEC3 warn
    class DUP,DEC2 bad
    class NORM,START,RATIONALE neutral
```

The algorithm, its thresholds and its limits are documented in
[CLASSIFICATION-METHODOLOGY.md](CLASSIFICATION-METHODOLOGY.md).

## 4. Clustering in detail

```mermaid
flowchart TB
    subgraph STEP1["1. Build the similarity graph"]
        A1["For every pair of questions"] --> A2{"Normalised forms equal?"}
        A2 -->|"yes"| A3["Edge with weight 1.00"]
        A2 -->|"no"| A4["Compute TF-IDF cosine"]
        A4 --> A5["Compute difflib ratio"]
        A5 --> A6{"Either signal clears<br/>its threshold?"}
        A6 -->|"yes"| A3
        A6 -->|"no"| A7["No edge"]
    end

    subgraph STEP2["2. Anchor instead of chaining"]
        B1["For each question in document order"] --> B2["Compare against cluster canonicals"]
        B2 --> B3{"A canonical matches?"}
        B3 -->|"yes, best match"| B4["Join that cluster"]
        B3 -->|"no"| B5["Open a new cluster"]
    end

    subgraph STEP3["3. Elect the canonical"]
        C1["Score every member on clarity"] --> C2["Elect the clearest phrasing"]
        C2 --> C3{"Still clears the threshold<br/>against the new canonical?"}
        C3 -->|"yes"| C4["Keep in cluster"]
        C3 -->|"no"| C5["Eject into its own cluster"]
    end

    A3 --> B1
    A7 --> B1
    B4 --> C1
    B5 --> C1
    C4 --> D1["Cluster with a canonical<br/>and a written decision"]
    C5 --> D1

    classDef good fill:#d1fae5,stroke:#10b981,color:#065f46
    classDef warn fill:#fef3c7,stroke:#f59e0b,color:#78350f
    classDef bad fill:#ffe4e6,stroke:#f43f5e,color:#881337
    class A3,C4,D1 good
    class A6,B3,C3 warn
    class A7,C5 bad
```

## 5. Theme taxonomy

```mermaid
flowchart TB
    ROOT["Every question in the corpus"] --> GEN["Generative AI and Multimodal Learning"]
    ROOT --> RL["Reinforcement Learning and Control"]
    ROOT --> CLU["Unsupervised Learning and Clustering"]
    ROOT --> EVA["Model Evaluation and Metrics"]
    ROOT --> CLS["Classification and Decision Boundaries"]
    ROOT --> REG["Supervised Learning and Regression"]
    ROOT --> BIAS["Bias, Variance and Fairness"]
    ROOT --> DATA["Data Preparation and Quality"]
    ROOT --> MLOPS["Model Deployment and Lifecycle"]
    ROOT --> DL["Neural Networks and Representation Learning"]
    ROOT --> PARA["ML Paradigms and Problem Framing"]
    ROOT --> PROB["Applied Problem Solving and Case Studies"]

    ROOT -->|"comparative paradigm rule"| PARA
    ROOT -->|"word boundary keyword match"| GEN

    GEN --> G1["text, image, audio and video generation"]
    RL --> R1["policies, Q-learning, planning, bandits"]
    CLU --> C1["k-means, k-medoids, hierarchical, density based"]
    EVA --> E1["ROC, AUC, precision, recall, F1, cost"]
    CLS --> L1["binary, multiclass, multi-label, imbalance"]
    REG --> G2["linear regression, gradient descent, losses"]
    BIAS --> B1["prediction bias, variance, fairness"]
    DATA --> D1["missing values, outliers, encoding, scaling"]
    MLOPS --> M1["pipelines, reproducibility, monitoring"]
    DL --> N1["perceptrons, activations, embeddings, regularisation"]
    PROB --> P1["healthcare, traffic, property, robotics"]

    classDef root fill:#4f46e5,stroke:#312e81,color:#ffffff
    classDef branch fill:#e0e7ff,stroke:#6366f1,color:#312e81
    classDef leaf fill:#f1f5f9,stroke:#94a3b8,color:#334155
    class ROOT root
    class GEN,RL,CLU,EVA,CLS,REG,BIAS,DATA,MLOPS,DL,PARA,PROB branch
    class G1,R1,C1,E1,L1,G2,B1,D1,M1,N1,P1 leaf
```

## 6. Data model

```mermaid
erDiagram
    QUESTION {
        int id PK
        string text
        string theme
        string classification
        string recommendation
        float similarity
        int canonicalId FK
        int groupId FK
        int answerId FK
    }

    CLUSTER {
        int groupId PK
        int canonicalId FK
        int size
        float maxSimilarity
    }

    THEME {
        string key PK
        string label
        string description
        int count
    }

    ANSWER {
        int id PK
        string question
        int wordCount
        string html
    }

    STATS {
        int questionMarkCount
        int questionCount
        int uniqueCount
        int duplicateCount
        int nearDuplicateCount
        int clusterCount
        int themeCount
    }

    QUESTION }o--|| CLUSTER : "belongs to"
    QUESTION }o--|| THEME : "classified as"
    QUESTION }o--o| ANSWER : "answered by"
    CLUSTER ||--o{ QUESTION : "contains"
    STATS }o--|| THEME : "aggregates"
```

## 7. The question lifecycle

```mermaid
flowchart TB
    A["Question appears in the<br/>source Word document"] --> B["Paragraph ends with a question mark"]
    B --> C["Recorded in the inventory<br/>with a stable question id"]
    C --> D["Normalised for comparison"]
    D --> E{"Equivalent phrasing<br/>elsewhere?"}
    E -->|"no"| F["Unique<br/>retain"]
    E -->|"yes, identical"| G["Duplicate<br/>merge"]
    E -->|"yes, reworded"| H["Near-duplicate<br/>consolidate"]
    F --> I["Answer matched by heading"]
    G --> I
    H --> I
    I --> J["Answer matched by similarity<br/>for exam-styled variants"]
    J --> K["Published to questions.json<br/>with theme, decision and rationale"]
    K --> L["Rendered in the inventory table"]
    L --> M["Audit trail in the detail drawer"]
    M --> N["Reader opens the linked answer"]

    classDef unique fill:#d1fae5,stroke:#10b981,color:#065f46
    classDef dup fill:#ffe4e6,stroke:#f43f5e,color:#881337
    classDef near fill:#fef3c7,stroke:#f59e0b,color:#78350f
    classDef plain fill:#e2e8f0,stroke:#64748b,color:#1e293b
    class F unique
    class G dup
    class H near
    class A,B,C,D,E,I,J,K,L,M,N plain
```

## 8. Front end design

The application is deliberately plain: one HTML file, one stylesheet, one
script. There is no bundler, no framework and no runtime dependency, which
means the deployable artefact is exactly what is in the repository.

| Concern | Approach |
| --- | --- |
| Theming | CSS custom properties on `:root` and `[data-theme]`, switched by one attribute |
| Charts | Hand-drawn inline SVG generated from the payload, no charting library |
| Markdown | Answer bodies are rendered to HTML at build time, so the browser needs no Markdown runtime |
| Search | Client side, debounced at 160 ms, with the matched term highlighted |
| Command palette | `Ctrl` + `K`, searches questions and answers together |
| Diagrams | Mermaid is rendered to SVG at build time and inlined, so the browser never loads Mermaid |
| Motion | Every transition is disabled under `prefers-reduced-motion` |
| Offline | The application has no runtime network dependency beyond its own three JSON files |

## 9. Design decisions and their reasons

| Decision | Reason |
| --- | --- |
| Static site rather than a server | The payload is fully derived from a committed document, so a server would add cost and risk without adding capability. |
| Canonical-anchored clustering rather than single linkage | Single linkage merged unrelated topics through intermediate matches. Anchoring guarantees that every member is genuinely similar to the question it is reported against. |
| Earliest plain phrasing as canonical | In an examination paper the first occurrence is the original item and later phrasings are restatements of it. |
| Pre-render the Markdown | Removes a runtime dependency and a parsing cost, and keeps the answers searchable. |
| Commit the generated payload | The site works from any commit, and CI verifies the payload is not stale. |
| Vendor the Mermaid runtime | The build stays reproducible and offline, and CI does not depend on a CDN. |