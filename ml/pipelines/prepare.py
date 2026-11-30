from pathlib import Path

import pandas as pd

from ml.data_ingestion.uci import DATASET_PAGE, download, load_archive, sha256
from ml.features.definitions import TARGET
from ml.features.engineering import engineer
from ml.pipelines.io import write_json
from ml.preprocessing.split import stratified_split
from ml.validation.profile import validate


def prepare(data_dir: Path, seed: int, source: Path | None = None) -> dict:
    archive = download(data_dir / "raw", source)
    clean, profile = validate(load_archive(archive))
    clean = clean.reset_index(drop=True)
    split_indices = stratified_split(clean, seed)
    clean["split"] = ""
    for partition, indices in split_indices.items():
        clean.loc[indices, "split"] = partition
    processed = data_dir / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(processed / "customers.parquet", index=False)
    features = pd.concat([clean[["source_id", TARGET, "split"]], engineer(clean)], axis=1)
    features.to_parquet(processed / "features.parquet", index=False)
    profile.update(
        dataset_sha256=sha256(archive),
        source=DATASET_PAGE,
        split_seed=seed,
        splits={
            name: {"rows": len(indices), "default_rate": float(clean.loc[indices, TARGET].mean())}
            for name, indices in split_indices.items()
        },
    )
    write_json(processed / "profile.json", profile)
    return profile
