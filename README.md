# CreditRisk AI

The hosted dashboard requires reviewer credentials from the project owner. [Open the live dashboard](https://creditrisk-ai-q9c5.onrender.com/)

CreditRisk AI estimates **next-month credit card payment default** from six historical statements. It combines a reproducible training pipeline, calibrated inference with SHAP, and a local review workspace. The review categories help prioritize a human review queue. Qualified reviewers retain decision responsibility. This is an educational prototype for a 2005 Taiwanese card cohort.

## What the workspace does

- Scores individual histories and CSV batches, records model and request identifiers, and computes signed SHAP explanations.
- Displays prediction history, risk and activity summaries, held-out metrics, subgroup errors, and recent inference feature drift.
- Trains Dummy, Logistic Regression, Random Forest, and XGBoost candidates. MLflow records experiments and registers the selected candidate for explicit review.
- Uses Python 3.11, Pandas, NumPy, scikit-learn, XGBoost, SHAP, Matplotlib, Seaborn and Joblib. The app uses FastAPI, Pydantic, Uvicorn, SQLAlchemy, Alembic, PostgreSQL, React, TypeScript, Tailwind CSS, Recharts and Lucide. Docker Compose runs the local stack and GitHub Actions checks builds and tests.

## Measured results

The official [UCI Default of Credit Card Clients dataset](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients) contributed **30,000** validated records, including **6,636** defaults (22.12%). Grouped stratification produced 21,049 training, 4,501 validation and 4,450 test records. One group contains all records with identical financial inputs.

| Candidate | Validation ROC-AUC | Average precision | Trapezoidal PR-AUC | Brier |
| --- | ---: | ---: | ---: | ---: |
| Dummy prior | 0.5000 | 0.2255 | 0.6128† | 0.1747 |
| Logistic regression | 0.7545 | 0.4957 | 0.4948 | 0.1452 |
| **Random forest** | **0.7763** | **0.5497** | **0.5495** | **0.1379** |
| XGBoost | 0.7722 | 0.5455 | 0.5454 | 0.1386 |

† The constant classifier has one score. Linear interpolation from its prevalence point to the conventional precision-one, recall-zero endpoint inflates its trapezoidal area. Average precision gives this classifier its observed prevalence and is used for selection.

The selected calibrated random forest reached **0.7816 ROC-AUC**, **0.5486 PR-AUC**, **0.1336 Brier** and **0.4317 KS** on the held-out test set. At the validation-derived 22.14% cutoff it produced **619 true positives**, **347 false negatives**, **2,748 true negatives** and **736 false positives**. A rule assigning every test record to non-default would have scored 78.29% accuracy while finding zero defaults. See [evaluation results](docs/evaluation_results.md) for full operating-point metrics, error analysis and subgroup comparisons.

## Architecture

```mermaid
flowchart LR
  Analyst[Reviewer] --> Dashboard["React dashboard"]
  Dashboard --> API["FastAPI REST API"]
  API --> Scorer["Calibrated model + SHAP"]
  API --> DB[("PostgreSQL")]
  API --> Monitor["Traffic, validation and PSI"]
  Monitor --> DB
  Trainer["Offline training pipeline"] --> Registry["MLflow experiments and registry"]
  Trainer --> Bundle["Versioned artifact and evaluation"]
  Registry --> Review["Explicit operator review"]
  Bundle --> Review
  Review --> Manifest["Active release manifest"]
  Manifest --> Scorer
```

```mermaid
flowchart TD
  U["UCI ZIP + SHA-256"] --> V["Schema checks and profiling"]
  V --> S["Grouped stratification · approximately 70/15/15"]
  S --> T["Training group CV and hyperparameter tuning"]
  T --> C["Train-only out-of-fold calibration"]
  C --> W["Validation selection and threshold tuning"]
  W --> E["Held-out test · selected model"]
  E --> M["MLflow registry + Joblib release"]
  M --> R["Review, promote, then restart API"]
```

```mermaid
erDiagram
  DATASETS ||--o{ CUSTOMERS : identifies
  CUSTOMERS ||--|| CREDIT_HISTORY : owns
  CUSTOMERS ||--o{ MONTHLY_REPAYMENTS : contains
  CUSTOMERS ||--|| ENGINEERED_FEATURES : has
  MODEL_VERSIONS ||--o{ PREDICTIONS : scored
  PREDICTIONS o|--o{ AUDIT_LOGS : records
  DATASETS {
    string sha256 PK
    json profile
  }
  CUSTOMERS {
    string id PK
    string dataset_sha256 FK
    string split
  }
  MONTHLY_REPAYMENTS {
    string customer_id PK,FK
    integer month_offset PK
    integer bill_amount
    integer payment_amount
    integer repayment_status
  }
  MODEL_VERSIONS {
    string version PK
    string dataset_sha256
    string registry_version
  }
  PREDICTIONS {
    string id PK
    string model_version FK
    float probability
    string risk
  }
  AUDIT_LOGS {
    integer id PK
    string prediction_id FK
    string request_id
    string event
  }
```

The public training cohort can be loaded into the warehouse separately from inference. It uses pseudonymous keys. Runtime storage keeps the features required for monitoring, SHAP explanations, and assessment audit events. See [architecture](docs/architecture.md) and the [SQL examples](sql/).

## Quick start with Docker Compose

Use Docker Engine with Compose v2. Copy the example, then give the isolated local database a URL-safe password (letters, numbers and hyphens work without percent encoding).

```sh
cp .env.example .env
docker compose up --build -d
docker compose run --rm trainer python -m ml.pipelines.cli prepare
docker compose run --rm trainer python -m ml.pipelines.cli load-database
docker compose run --rm trainer python -m ml.pipelines.cli train
```

Inspect the returned candidate and its validation metrics before promotion. `<release>` is the version printed by training and recorded in `artifacts/candidate.json`.

```sh
docker compose run --rm trainer python -m ml.pipelines.cli evaluate <release>
docker compose run --rm trainer python -m ml.pipelines.cli promote <release>
docker compose restart backend
```

Open the [dashboard](http://localhost:5173), [FastAPI docs](http://localhost:8000/docs), and [MLflow UI](http://localhost:5000). Run **New assessment → Load UCI sample → Calculate assessment**. CSV templates, history, performance, monitoring, and documentation are available in the sidebar.

## Run natively

Prerequisites are Python 3.11 and Node 22. On macOS, install the OpenMP runtime with `brew install libomp` for XGBoost. Linux needs `libgomp`. A fresh native install defaults to a local SQLite database for convenience. Set `DATABASE_URL` to a PostgreSQL URL before migrating to use the warehouse and the PostgreSQL runtime.

```sh
make install
make download
make prepare
make train
make evaluate VERSION=<release>
make promote VERSION=<release>
make migrate
make load-database
```

Run `make api` and `make frontend` in separate terminals. `make tracking` opens the local MLflow run store. See [deployment](docs/deployment.md) for release verification, promotion and restart instructions.

## Methodology and responsible use

- The common feature function derives utilization, bill volatility, payment consistency, late or missed payment counts and recent-versus-older trends. Learned imputation and scaling fit within the training folds. See [feature dictionary](docs/feature_dictionary.md).
- Candidates use grouped cross-validation and imbalance-aware fitting. A sigmoid fits to train-only out-of-fold scores. Validation average precision minus Brier score selects the release. A configurable illustrative false-negative to false-positive cost ratio sets the central review cutoff. See [model card](docs/model_card.md).
- Opaque assessment IDs are searchable. The inference contract excludes demographic attributes and customer identifiers. Fairness diagnostics use demographics offline, and measured error rates can vary across groups. SHAP contributions describe associations in this model.
- PSI compares observed inputs with training distributions. Monitoring needs a minimum observation count and separates input shift from outcome-based performance. The historical cohort limits external validity and cannot establish suitability for underwriting. Keep this instance on loopback and use public demo data.

## Verification and reference

```sh
make lint
make build
make test
```

The API tests use a real active release. The PostgreSQL suite also needs `TEST_DATABASE_URL` pointing at a dedicated test database. GitHub Actions prepares the official data, trains and promotes a candidate in an isolated workspace, runs the suite with PostgreSQL, and checks container builds.

- [API documentation](docs/api_documentation.md)
- [Executed-data notebook source](notebooks/exploratory_analysis.ipynb)
- [Dataset card](docs/dataset_card.md)
- [Interview guide](docs/interview_guide.md)
- [Résumé description](docs/resume.md)

Future work includes temporal and external validation, outcome capture and label-delay handling, deployment authentication, and asynchronous batch jobs with automated capacity testing.
