# Architecture

The React client sends same-origin calls to the FastAPI API through Vite in development and Nginx in Compose. Request and response payloads use the OpenAPI contract. The API loads the active model and its metadata at startup, verifies the Joblib bundle hash, and stores the release in the warehouse. Restart the API after a reviewed promotion.

## Data and model boundaries

- Ingestion downloads the UCI ZIP to a bounded temporary file and reads its named workbook directly. Validation checks source columns, numeric and categorical domains, source identifiers, missingness, repeats and label balance. Prepared Parquet files and the profile live under `data/processed`.
- Duplicate source identifiers are quarantined. Identical model inputs across different accounts stay in one split group. Three groups of folds allocate approximately 70%, 15%, and 15% while retaining stratification. Feature engineering is row-local. Imputation and scaling learn statistics inside cross-validation folds.
- The calibration and model-selection datasets remain separate. Calibration uses three training-only folds, with one out-of-fold score per record from classifiers fit with the selected parameters. The selected model uses the whole training split for its final base fit. The validation set sets selection and review thresholds. Test labels are read for evaluation after the selection is locked.
- MLflow stores all four trained pipelines, feature schema, provenance and measured artifacts. The chosen model gets a registry version and a portable Joblib serving bundle. Manual promotion verifies validation gates, the bundle hash, a sample prediction and the MLflow run association. The API follows the local active manifest. The registry alias also records the review.
- PostgreSQL stores optional versioned cohort imports, monthly histories and financial features. Demographics remain in the private local offline data copy. Real assessments are independent of the cohort tables and use generated IDs.
- Predictions and creation events are committed together. Validation statistics use audit events with aggregate invalid-row counts. Requests log method, route, status, request ID and duration. The body and values stay out of standard request logs. Successful inference stores engineered features and explanation data for audit and PSI.
- Runtime requests use bounded bodies and synchronous scoring in a threadpool. A per-process lock guards the SHAP explainer. The batch endpoint performs partial success for independently validated rows with one transaction for the valid results and batch error count.

## Scaling and recovery

Use separate training and serving jobs, a model artifact store with controlled writes, API authentication, operator roles, and encrypted persistence before expanding use. Partition the prediction table by time, archive old events, precompute windowed drift histograms, and queue large uploads for asynchronous inference. Large parity checks should time explanation generation separately from model scoring.

The local manifest is the serving authority. If registry and manifest diverge after an interrupted promotion, rerun explicit promotion for the intended verified version and restart the API. Roll back by selecting an earlier candidate that meets the same gates. Existing assessment records retain their original model versions.
