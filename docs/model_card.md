# Model card

## Intended use

CreditRisk AI demonstrates calibrated next-month credit card default estimates and decision support for human reviewers. Training uses a historical Taiwanese credit card cohort. Any real credit decision requires independently validated underwriting controls and qualified review.

## Model and evaluation

The measured release is a scikit-learn random forest with 140 trees, depth 8, minimum leaf size 35, balanced subsample weights, and an out-of-fold sigmoid calibrator. Input features are financial only. Missing financial values are handled with train-fit median imputation. Missing histories at inference are permitted with at least one observation per type. The historical training cohort has complete raw fields, so missingness at serving warrants monitoring.

The model was chosen using validation average precision minus Brier score, with ROC-AUC as a tie-break. The held-out test set is scored after selection. Metrics, confusion counts, validation thresholds, error patterns, and subgroup error rates appear in [evaluation results](evaluation_results.md). The active runtime card reports the version and training configuration of the deployed release.

## Review categories

| Estimated default probability | Category | Illustrative recommendation |
| --- | --- | --- |
| Below 7.78% | Low | Standard review |
| 7.78% to below 22.14% | Moderate | Additional documentation required |
| 22.14% to below 69.14% | High | Manual risk assessment |
| 69.14% and above | Very high | Priority human review |

Displayed thresholds are rounded. Classification uses full-precision validation thresholds stored in the release. The lower and upper thresholds combine validation quantiles and the central threshold. The central threshold minimizes illustrative cost with false negatives weighted 4 and false positives weighted 1. No monetary loss or regulatory trade-off is asserted.

## Explanations, fairness and limits

Permutation SHAP explains the final calibrated probability. Signed values are additive relative to a training background of 24 rows, up to numerical tolerance. Global importance is mean absolute contribution over 180 held-out cases. Two permutation passes trade attribution variance for latency. Correlated or redundant features can share credit in a background-dependent way.

Subgroup metrics use source sex, education, marital and age groups only during offline evaluation. Groups under 30 total observations have suppressed metrics. Remaining denominators and historical sampling uncertainty still constrain conclusions. Financial variables may encode proxy effects. There is no external validation or demographic parity claim.

Input stability is monitored with PSI. Assessments have no live observed outcomes. A model can retain stable input distributions while its outcome relationship changes.
