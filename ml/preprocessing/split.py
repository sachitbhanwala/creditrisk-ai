import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from ml.features.definitions import INPUT_COLUMNS, TARGET


def groups_for(frame: pd.DataFrame) -> np.ndarray:
    return pd.util.hash_pandas_object(frame[INPUT_COLUMNS], index=False).to_numpy()


def stratified_split(frame: pd.DataFrame, seed: int) -> dict[str, np.ndarray]:
    """Assign 14/3/3 of 20 stratified folds; identical financial histories stay together."""
    splitter = StratifiedGroupKFold(n_splits=20, shuffle=True, random_state=seed)
    folds = [fold for _, fold in splitter.split(frame, frame[TARGET], groups_for(frame))]
    return {
        "train": np.sort(np.concatenate(folds[6:])),
        "validation": np.sort(np.concatenate(folds[3:6])),
        "test": np.sort(np.concatenate(folds[:3])),
    }
