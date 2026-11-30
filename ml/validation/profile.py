import numpy as np
import pandas as pd

from ml.data_ingestion.uci import SOURCE_COLUMNS
from ml.features.definitions import BILLS, INPUT_COLUMNS, LIMIT, PAYMENTS, STATUSES, TARGET

RANGES = {
    "source_id": (1, None),
    LIMIT: (1, None),
    "sex": (1, 2),
    "education": (0, 6),
    "marriage": (0, 3),
    "age": (18, 120),
    TARGET: (0, 1),
    **{column: (0, None) for column in PAYMENTS},
    **{column: (-2, 8) for column in STATUSES},
}


def validate(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    if len(set(raw.columns)) != len(raw.columns) or set(raw.columns) != set(SOURCE_COLUMNS):
        raise ValueError("Dataset schema does not match the approved UCI contract")
    if raw.empty:
        raise ValueError("Dataset is empty")
    numeric = raw[SOURCE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    invalid = raw.notna() & numeric.isna()
    invalid |= numeric.notna() & (~np.isfinite(numeric) | numeric.mod(1).ne(0))
    for name, (minimum, maximum) in RANGES.items():
        invalid[name] |= numeric[name].lt(minimum)
        if maximum is not None:
            invalid[name] |= numeric[name].gt(maximum)

    repeated_id = numeric["source_id"].notna() & numeric["source_id"].duplicated(keep=False)
    complete = numeric.notna().all(axis=1)
    eligible = ~invalid.any(axis=1) & ~repeated_id & complete
    valid = numeric.loc[eligible]
    # Distinct customers with identical observed inputs can have different outcomes.
    # Preserve those observations and keep identical model inputs together at split time.
    repeated_inputs = valid.duplicated(subset=INPUT_COLUMNS, keep=False)
    repeated_observations = valid.duplicated(subset=[*INPUT_COLUMNS, TARGET], keep=False)
    clean = valid.astype("int64")
    if clean.empty or set(clean[TARGET]) != {0, 1}:
        raise ValueError("Clean dataset must retain both default outcomes")
    profile = {
        "rows_raw": len(raw),
        "rows_clean": len(clean),
        "rows_quarantined": int((~eligible).sum()),
        "missing_counts": {k: int(v) for k, v in raw.isna().sum().items()},
        "missing_rates": {k: float(v) for k, v in raw.isna().mean().items()},
        "invalid_counts": {k: int(v) for k, v in invalid.sum().items()},
        "duplicate_id_rows": int(repeated_id.sum()),
        "duplicate_model_input_rows": int(repeated_inputs.sum()),
        "duplicate_input_and_label_rows": int(repeated_observations.sum()),
        "negative_bill_cells": int(clean[BILLS].lt(0).sum().sum()),
        "education_other_rows": int((~clean["education"].isin([1, 2, 3])).sum()),
        "undocumented_marriage_rows": int(clean["marriage"].eq(0).sum()),
        "default_count": int(clean[TARGET].sum()),
        "non_default_count": int(clean[TARGET].eq(0).sum()),
        "default_rate": float(clean[TARGET].mean()),
    }
    return clean, profile
