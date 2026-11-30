# REST API

Local FastAPI serves Swagger at `http://localhost:8000/docs` and the schema at `/openapi.json`. Successful inference requires an active model and migrated storage.

| Method | Route | Response |
| --- | --- | --- |
| GET | `/health` | Storage reachability and model readiness |
| GET | `/api/v1/model/info` | Active release, registry, training, feature and source metadata |
| GET | `/api/v1/model/sample` | Financial fields of one public UCI example |
| POST | `/api/v1/predict` | Saved assessment, calibrated probability, category, recommendation and SHAP |
| POST | `/api/v1/predict/batch` | Valid scored rows, invalid row details and distribution |
| GET | `/api/v1/predictions` | Filtered and paginated assessment history |
| GET | `/api/v1/predictions/{id}` | Assessment and stored explanation |
| GET | `/api/v1/analytics/overview` | Counts, mean probability, categories, activity and recent rows |
| GET | `/api/v1/analytics/model-performance` | Four validation runs and selected held-out metrics and curves |
| GET | `/api/v1/analytics/feature-importance` | Global mean absolute SHAP contribution |
| GET | `/api/v1/monitoring/drift` | Windowed PSI for the active model or insufficient data |
| GET | `/api/v1/monitoring/health` | Inference counts, latency, validation events, missingness and versions |

## Score the public example

```sh
curl -fsS http://localhost:8000/api/v1/model/sample |
  curl -fsS -H 'Content-Type: application/json' --data-binary @- http://localhost:8000/api/v1/predict
```

Send `credit_limit` and each of `bill_1`–`bill_6`, `payment_1`–`payment_6` and `status_1`–`status_6`. Month 1 is latest. A credit limit must be at least NT$0.01. Bills may be negative, payments must be nonnegative, and status codes are integers from -2 to 8. Monthly fields may be JSON `null` with at least one reported value of each type. Unknown fields are rejected. Money is in NT dollars.

CSV uses these same headers, any column order, and blank cells for unknown inputs. Send raw UTF-8 CSV as `text/csv`. The default cap is 262,144 bytes and 200 data rows. Repeated header names, extra columns, malformed encoding, and over-limit files are rejected. Independently invalid rows are reported without storing those rows. Row 1 is the header and each subsequent parsed CSV record increments the row number. Successful records are committed transactionally.

```sh
curl -fsS -H 'Content-Type: text/csv' --data-binary @histories.csv \
  http://localhost:8000/api/v1/predict/batch
```

History filters accept `search` for an assessment ID or model release substring, `risk` for the four category codes, `since` and `until` as inclusive UTC dates, `page` from 1, and `page_size` from 1 to 100.

Every response has an `X-Request-ID`. API errors also return `request_id` in JSON with `error.code`, `error.message`, and `error.details`. Invalid fields return 422, unsupported CSV content type 415, body or row limits 413, missing assessments 404, and unavailable model or storage 503. All review recommendations are advisory.
