# Interview guide

## Present the system in five minutes

1. Start with the target. A lender cares about default likelihood and the cost of delayed or unnecessary review. This dataset measures next-month credit card default in a historical Taiwanese cohort.
2. Walk through a public single assessment. Point out the estimated probability, validation-defined category and advisory recommendation. Show the signed SHAP contributions and open its history record to trace the model version and request ID.
3. Open model performance. Compare four validation candidates, explain the selected random forest and read the held-out confusion matrix. Then show calibration, error trade-offs and offline subgroup errors.
4. Open monitoring. PSI compares training bins with recent inference inputs and requires enough observations. The demo lacks outcome capture for performance monitoring.
5. Show MLflow runs, the explicit promotion step, and the PostgreSQL data model. Explain the boundary between the public cohort and assessment records.

## Questions and project-specific answers

| Question | Answer |
| --- | --- |
| Why start with logistic regression? | It is a strong regularized tabular baseline with simple fit diagnostics and coefficients interpretable in scaled feature space. Its validation ROC-AUC was 0.7545. |
| Why try XGBoost? | Histogram-based boosting learns nonlinear interactions and thresholds in tabular data. It scored 0.7722 validation ROC-AUC. The Random Forest won this dataset's configured selection rule. |
| What do the features capture? | Late status and consecutive delays encode payment discipline. Utilization and outstanding balances encode exposure. Bill volatility and recent-minus-older trends describe temporal changes in balances or payments. |
| Where could leakage arise? | IDs, outcomes, or repeated histories across folds can leak signal. Grouping duplicate inputs prevents history overlap. Learned imputation, scaling and fold weighting use only fitting rows. Validation selects the model and thresholds. |
| Why report ROC-AUC and PR-AUC? | ROC-AUC expresses ranking across both classes and KS is the maximum ROC separation. Precision–recall emphasizes the positive class and depends on prevalence. The constant baseline illustrates why average precision is easier to interpret than a trapezoid in degenerate cases. |
| How is imbalance handled? | Split and cross-validation assignments are stratified by outcome subject to grouping. Logistic and forest models use balanced weights, and XGBoost learns fold-local class weights. The Dummy baseline uses the observed train prior. |
| How are probabilities calibrated? | A sigmoid is fit to scores generated when each training record is out of fold. The full training fit supplies runtime scores. Brier scores and reliability curves assess calibration after fitting. |
| Why is accuracy insufficient? | The 21.71% default prevalence on the test split lets an always-negative rule attain 78.29% accuracy and zero recall. The selected illustrative cutoff trades more review workload for early detection. |
| What is a SHAP value here? | A signed attribution in probability units relative to a training background. The contributions and baseline sum back to the calibrated score. Associations and correlated inputs influence the allocation. |
| What does MLflow track? | Feature definitions, source SHA-256, seed, parameters, timing, validation metrics, plots and logged models, with held-out results for the selected candidate. Review assigns a registry alias and atomically updates the serving manifest. |
| How is drift measured? | PSI compares proportions in frozen training quantile bins and a dedicated missingness bin against recent active-model records. Sample size and warning cutoffs are configurable. |
| How is training-serving skew avoided? | One pure feature function runs before both training and inference. The identical fitted imputer, scaler if relevant, classifier and calibrator are serialized and reused. |
| Where is SQL used? | The API commits predictions and audit events together. SQL calculates filtered history and aggregates. The warehouse examples use joins, cohort grouping, CTEs, rolling averages and validation reconciliation. |
| What makes it deployable? | Local Docker images, Compose service health checks, database migrations, fixed direct dependencies, request tracing, and separate registry and API responsibilities. |
| What does fairness verification establish? | It measures held-out group differences in error rates at the chosen cutoff. Historical category definitions, small groups, and proxies limit conclusions. Live sensitive attributes are excluded. |
| How would you scale to millions of records? | Partition storage and archive data on retention schedules, queue and shard batch jobs, vectorize scoring, move expensive SHAP to asynchronous workers, and precompute monitoring histograms. Set capacity goals and measure outcomes over time. |
