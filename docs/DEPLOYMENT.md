# Deployment

## Overview

The application is a static bundle. It is published to GitHub Pages by the
`deploy-pages.yml` workflow, and it can be served from any static host.

```mermaid
flowchart LR
    subgraph GitHub["GitHub"]
        REPO["Repository<br/>OumaCavin/advanced-<br/>machine-learning-solutions"]
        ACT["GitHub Actions runner"]
        ART["Pages artifact"]
        PAGES["GitHub Pages<br/>project site"]
    end

    subgraph Origin["Origin"]
        GITHUBAPI["github.com<br/>commit history and releases"]
        RAW["raw.githubusercontent.com<br/>source data and reports"]
    end

    subgraph Client["Client"]
        BROWSER["Browser"]
        LOCAL["local preview<br/>python -m http.server"]
        CACHE["Browser cache"]
    end

    subgraph Consumer["Consumer"]
        READER["Reader or examiner"]
        MARKER["Marker or lecturer"]
    end

    REPO --> ACT
    ACT --> ART
    ART --> PAGES
    PAGES --> BROWSER
    BROWSER --> CACHE
    CACHE --> READER
    REPO --> GITHUBAPI
    REPO --> RAW
    GITHUBAPI --> MARKER
    LOCAL --> BROWSER

    classDef gh fill:#dbeafe,stroke:#3b82f6,color:#1e3a8a
    classDef serve fill:#d1fae5,stroke:#10b981,color:#065f46
    classDef client fill:#ede9fe,stroke:#8b5cf6,color:#4c1d95
    class REPO,ACT,ART,PAGES,GITHUBAPI,RAW gh
    class PAGES serve
    class BROWSER,LOCAL,CACHE client
```

## The pipeline

```mermaid
flowchart LR
    subgraph Trigger["Triggers"]
        PUSH["Push to main"]
        PR["Pull request"]
        TAG["Release tag"]
        SCHED["Weekly schedule"]
    end

    subgraph Gates["Quality gates - ci.yml"]
        LINT["ruff lint"]
        TEST["pytest suite"]
        BRAND["Branding and language scan"]
        JSON["JSON schema and payload checks"]
        DRIFT["Pipeline drift check<br/>regenerate and diff"]
        DIAG["Diagram drift check<br/>re-render and diff"]
    end

    subgraph Deploy["Delivery - deploy-pages.yml"]
        BUILD["Assemble app bundle"]
        ASSET["Optimise images and assets"]
        PAGE["Upload artifact"]
        PUBLISH["Publish to GitHub Pages"]
    end

    subgraph Serve["Serving"]
        URL["https://OumaCavin.github.io/<br/>advanced-machine-learning-solutions/"]
        CACHE["CDN edge cache"]
        USER["Reader"]
    end

    PUSH --> LINT
    PR --> LINT
    TAG --> LINT
    SCHED --> DRIFT
    LINT --> TEST --> BRAND --> JSON --> DRIFT --> DIAG
    DIAG -->|"pass"| BUILD
    DIAG -->|"fail"| STOP["Block the release"]
    BUILD --> ASSET --> PAGE --> PUBLISH --> URL --> CACHE --> USER

    classDef trigger fill:#dbeafe,stroke:#3b82f6,color:#1e3a8a
    classDef gate fill:#fef3c7,stroke:#f59e0b,color:#78350f
    classDef deliver fill:#d1fae5,stroke:#10b981,color:#065f46
    classDef bad fill:#ffe4e6,stroke:#f43f5e,color:#881337
    class PUSH,PR,TAG,SCHED trigger
    class LINT,TEST,BRAND,JSON,DRIFT,DIAG gate
    class BUILD,ASSET,PAGE,PUBLISH,URL,CACHE,USER deliver
    class STOP bad
```

## Enabling GitHub Pages

The workflow uses the `GitHub Actions` source for Pages. The first deployment
needs the Pages source set once in the repository settings, or through the
API:

```bash
gh api --method POST repos/OumaCavin/advanced-machine-learning-solutions/pages \
  -f build_type=workflow
```

After that, every push to `main` publishes a new deployment. The live URL is
`https://OumaCavin.github.io/advanced-machine-learning-solutions/`.

## What each gate protects

| Gate | Failure mode it prevents |
| --- | --- |
| `ruff check` | Style regressions and unused code reaching the repository |
| `mypy pipeline` | Type errors that only surface at runtime |
| `pytest` | A change to the classifier that silently alters the audit |
| `tools/check_repo.py` | Retired vendor branding or non-English content entering the repository |
| `tools/check_drift.py` | A committed payload that no longer matches the source document |
| Diagram drift check | Rendered diagrams that no longer match their Mermaid sources |
| Payload verification | A payload whose headline figures do not match the assertions |

## Local preview

```bash
make serve          # http://127.0.0.1:8000
```

The application fetches its JSON with relative paths, so it must be served
over HTTP rather than opened from the file system.

## Deploying to another host

The deployable artefact is the `app/` directory. It is self-contained apart
from the three JSON payloads it fetches relative to its own URL.

| Host | Configuration |
| --- | --- |
| GitHub Pages | Workflow based, already configured |
| Netlify | Build command `make build`, publish directory `app` |
| Vercel | Framework preset *Other*, output directory `app` |
| Cloudflare Pages | Build command `make build`, output directory `app` |
| Any static host | Copy `app/` to the document root |

No environment variables, secrets or server-side runtime are required.

## Rollback

Because the site is published from the repository, a rollback is a revert:

```bash
git revert <commit>
git push origin main
```

The workflow republishes the previous bundle within a couple of minutes.