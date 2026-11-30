# Measured model evaluation

Release `20261130T142622Z-e1d81a42` was trained on November 30, 2026 with seed 42. MLflow registered it as `creditrisk-default` version 2. The dataset archive SHA-256 is `56c885f84457f6680f8438f02bfcdac9579323d8a94465ee5f26e32baa727602`.

## Validation candidates

| Model | CV AP | ROC-AUC | PR-AUC | AP | Brier | Precision | Recall | F1 | KS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Dummy prior | 0.2211 | 0.5000 | 0.6128 | 0.2255 | 0.1747 | 0.2255 | 1.0000 | 0.3680 | 0.0000 |
| Logistic regression | 0.5111 | 0.7545 | 0.4948 | 0.4957 | 0.1452 | 0.4309 | 0.6483 | 0.5177 | 0.4032 |
| **Random forest** | 0.5666 | 0.7763 | 0.5495 | 0.5497 | 0.1379 | 0.4665 | 0.6512 | 0.5436 | 0.4344 |
| XGBoost | 0.5646 | 0.7722 | 0.5454 | 0.5455 | 0.1386 | 0.4455 | 0.6650 | 0.5336 | 0.4241 |

CV uses three grouped training folds. The other columns use the validation partition. Precision, recall and F1 use each candidate’s validation cost-minimizing cutoff. AP is average precision. The Dummy prior produces one score, so trapezoidal integration between prevalence and the synthetic zero-recall endpoint inflates its PR area. AP avoids this artifact and enters the selection rule.

Random forest achieved the highest validation AP minus Brier. Its fitted grid values were depth 8 and minimum leaf size 35. The threshold minimizing a 4:1 false-negative to false-positive cost was 22.1396%. Its lower and upper review boundaries were 7.7751% and 69.1381%.

## Selected model on the held-out test set

The test set had 4,450 accounts, including 966 observed defaults.

| Metric | Value |
| --- | ---: |
| Accuracy | 0.7566 |
| Precision | 0.4568 |
| Recall | 0.6408 |
| F1-score | 0.5334 |
| ROC-AUC | 0.7816 |
| Trapezoidal PR-AUC | 0.5486 |
| Average precision | 0.5488 |
| Brier score | 0.1336 |
| False positive rate | 0.2113 |
| False negative rate | 0.3592 |
| KS statistic | 0.4317 |

| Observed outcome | Predicted non-default | Predicted default |
| --- | ---: | ---: |
| Non-default | 2,748 | 736 |
| Default | 347 | 619 |

The 347 false negatives averaged 13.36% estimated probability and a latest repayment status of −0.38. The 736 false positives averaged 40.88% estimated probability and a status of 0.60. The concentration of missed defaults among lower latest statuses illustrates why the full history and human review matter.

| Review band | Accounts | Average estimate | Observed default rate |
| --- | ---: | ---: | ---: |
| Low | 911 | 5.94% | 5.38% |
| Moderate | 2,184 | 13.63% | 13.64% |
| High | 1,090 | 40.03% | 39.54% |
| Very High | 265 | 77.60% | 70.94% |

The highest band had a 77.60% mean estimate and a 70.94% observed default rate in a sample of 265. Review the quantitative calibration curve alongside band averages.

## Offline subgroup error rates

| Attribute | UCI code or age band | Accounts | FPR | FNR |
| --- | --- | ---: | ---: | ---: |
| Age | 30–44 | 2,229 | 19.47% | 40.48% |
| Age | 45–59 | 730 | 23.17% | 37.82% |
| Age | 60+ | 54 | 27.78% | 22.22% |
| Age | under 30 | 1,437 | 22.50% | 29.55% |
| Education | 1 | 1,562 | 17.91% | 44.33% |
| Education | 2 | 2,095 | 21.75% | 34.14% |
| Education | 3 | 733 | 27.21% | 24.55% |
| Education | other | 60 | 14.29% | 100.00% |
| Marriage | 1 | 2,003 | 21.04% | 36.98% |
| Marriage | 2 | 2,401 | 21.17% | 34.98% |
| Marriage | 3 | 41 | 21.88% | 33.33% |
| Marriage | unknown | 5 | — | — |
| Sex | 1 | 1,779 | 23.78% | 36.94% |
| Sex | 2 | 2,671 | 19.44% | 35.12% |

The FPR of UCI sex code 1 was 23.78%, versus 19.44% for code 2. Corresponding FNRs were 36.94% and 35.12%. These are descriptive differences at one operating point. Metrics for groups with fewer than 30 records are suppressed. A group also needs the relevant observed class to define its error rate.

Training emits ROC, precision–recall, calibration, confusion matrix, validation comparison, feature importance, and SHAP summary plots under `artifacts/releases/<release>/`. All curves and subgroup metrics are in `evaluation.json` and the active model API.
