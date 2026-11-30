# Dataset card

The UCI archive contains 30,000 credit card accounts from Taiwan. The features relate to six monthly statements from April–September 2005. The target is the binary next-month credit card payment default indicator, with 1 indicating default. Amounts are in New Taiwan dollars. Use the original source attribution and license terms when redistributing. [UCI archive and citation](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients) · [Dataset DOI](https://doi.org/10.24432/C55S3H)

| Check | Measured value |
| --- | ---: |
| Workbook records | 30,000 |
| Eligible records | 30,000 |
| Input nulls | 0 |
| Invalid values under documented ingestion rules | 0 |
| Repeated source identifier rows | 0 |
| Rows sharing the same 19 model inputs | 951 |
| Rows sharing model inputs and target | 892 |
| Negative bill cells retained | 3,932 |
| Defaults | 6,636 (22.12%) |
| Non-defaults | 23,364 (77.88%) |

Archive SHA-256 is `56c885f84457f6680f8438f02bfcdac9579323d8a94465ee5f26e32baa727602`.

The source workbook uses month suffix 0 for the latest repayment status and suffixes 2–6 for the remaining statuses. The input contract renumbers them 1–6 and aligns bill and payment histories by offset. Positive status codes represent reported delay. The project keeps observed nonpositive status codes distinct and permits negative statements. Education codes outside 1–3 are grouped as other, including code 4, and the marriage code 0 is grouped as unknown for offline subgroup reporting.

Identifiers, sex, education, marital status and age stay out of the feature contract. The warehouse imports financial history, split and outcome using a pseudonymous dataset-scoped key. It omits demographic attributes. Source rows and offline attributes are stored in local ignored data directories. The cohort, sampling period, recorded demographics and outcome definition limit applicability to other products, geographies and populations.
