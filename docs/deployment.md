# Local deployment and model operations

## Persistence

Compose binds the dashboard, API and MLflow ports to loopback. PostgreSQL is reachable from services within the Compose network. Named volumes preserve the PostgreSQL warehouse and MLflow tracking database and model artifacts. The trainer writes processed data and serving releases to repository bind mounts. FastAPI mounts the release directory read-only. `docker compose down` stops services. Named volumes persist.

Set `POSTGRES_PASSWORD` in a local ignored `.env`. Compose interpolates it into a database URL, so use URL-safe characters or encode reserved characters in the URL. Native PostgreSQL users set a `postgresql+psycopg://` URL and run `make migrate`, then optionally `make load-database`. The import inserts all tables in one transaction and is idempotent for a dataset hash and split seed.

## Train, review, promote

1. Prepare the UCI archive. `prepare --archive /absolute/path/dataset.zip` accepts an already downloaded official archive.
2. Run training in the same environment as promotion. Native training defaults to the workspace MLflow SQLite backend. Compose training uses the internal MLflow HTTP server. For a different server, export `MLFLOW_TRACKING_URI` before training and promotion.
3. Inspect `artifacts/candidate.json`, the candidate's `evaluation.json`, plots, release conditions, and MLflow runs. The full serving artifact is recorded separately from the evaluation JSON.
4. Run explicit promotion with the desired version. Gates require validation ROC-AUC of at least 0.65 and Brier at most 0.18 by default, with average precision and Brier both improving on the Dummy baseline. The run also checks the artifact SHA-256, inference output and MLflow registry provenance.
5. Restart the API. It validates and loads the artifact on startup. Query `/health` and `/api/v1/model/info` before serving a demo request.
6. Run `python -m scripts.verify_release` from the repository root in the training environment to check registry and serving prediction parity on the public example, including a missing input. The Compose trainer image includes this verification script.

To roll back, explicitly promote a prior verified release and restart the API. Registry and local paths are environment-specific. When moving an active bundle to another instance, copy `active.json` and its release directory together. A copy of a trusted bundle serves with no registry connection. Restrict write permission on all Joblib artifacts because deserialization executes trusted Python objects. The bundle also contains a small public-data training background for SHAP.

## Test and inspect

Set `TEST_DATABASE_URL` to a dedicated PostgreSQL test database before `make test`. The integration test creates the application schema, imports the public data and verifies a real persisted assessment and audit event. Evaluate the warehouse with `psql -f sql/validation_queries.sql`. `sql/schema.sql` is a schema reference. Apply migrations through Alembic.

For a notebook run from the workspace virtual environment:

```sh
. .venv/bin/activate
python -m nbconvert --execute --to notebook --output-dir artifacts/eda notebooks/exploratory_analysis.ipynb
```

The application is designed for a local single-reviewer demo. External deployment would require authentication, role-based access, TLS, policy controls for retention and audit immutability, rate limiting, secret management and outcome data. Store public or properly authorized data only.
