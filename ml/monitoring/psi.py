import numpy as np
import pandas as pd


def distribution(values: pd.Series, cuts: list[float]) -> np.ndarray:
    observed = values.dropna().to_numpy()
    bins = np.searchsorted(cuts, observed, side="right")
    return np.append(np.bincount(bins, minlength=len(cuts) + 1), values.isna().sum())


def reference_profile(features: pd.DataFrame) -> dict:
    reference = {}
    for name, series in features.items():
        observed = series.dropna()
        if observed.nunique() == 1:
            value = float(observed.iloc[0])
            cuts = [value, float(np.nextafter(value, float("inf")))]
        elif observed.empty:
            cuts = []
        else:
            cuts = sorted(set(observed.quantile(np.arange(0.1, 1, 0.1)).tolist()))
        reference[name] = {"cuts": cuts, "counts": distribution(series, cuts).tolist()}
    return reference


def psi(reference: list[int], current: list[int]) -> float:
    expected, actual = np.array(reference, dtype=float), np.array(current, dtype=float)
    if expected.shape != actual.shape or expected.sum() == 0 or actual.sum() == 0:
        raise ValueError("PSI requires comparable, nonempty distributions")
    # Pseudocount smooths empty buckets without dividing by zero.
    expected, actual = expected + 0.5, actual + 0.5
    expected, actual = expected / expected.sum(), actual / actual.sum()
    return float(((actual - expected) * np.log(actual / expected)).sum())
