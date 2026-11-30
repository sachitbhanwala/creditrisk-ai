import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pandas as pd
from sqlalchemy import insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from backend.app.core.config import Settings
from backend.app.core.database import database
from backend.app.models.database import (
    CreditHistory,
    Customer,
    Dataset,
    EngineeredFeatures,
    MonthlyRepayment,
)
from ml.data_ingestion.uci import ARCHIVE_NAME, sha256
from ml.features.definitions import FEATURE_COLUMNS
from ml.features.engineering import engineer


def ingest(data_dir: Path) -> dict:
    profile = json.loads((data_dir / "processed/profile.json").read_text())
    version = profile["dataset_sha256"]
    if sha256(data_dir / "raw" / ARCHIVE_NAME) != version:
        raise ValueError("Processed dataset hash does not match the raw archive")
    customers = pd.read_parquet(data_dir / "processed/customers.parquet")
    features = engineer(customers).astype(object).where(lambda frame: pd.notna(frame), None)
    features = features.to_dict("records")
    engine, sessions = database(Settings().database_url)
    try:
        with sessions.begin() as session:
            insert_version = pg_insert if engine.dialect.name == "postgresql" else sqlite_insert
            statement = (
                insert_version(Dataset)
                .values(sha256=version, source=profile["source"], profile=profile)
                .on_conflict_do_nothing(index_elements=[Dataset.sha256])
                .returning(Dataset.sha256)
            )
            if session.scalar(statement) is None:
                existing = session.get(Dataset, version)
                if existing.profile["split_seed"] != profile["split_seed"]:
                    raise ValueError("This dataset is already loaded with a different split seed")
                return {"dataset_sha256": version, "inserted": 0}
            for start in range(0, len(customers), 1000):
                people, histories, months, engineered = [], [], [], []
                for row in customers.iloc[start : start + 1000].itertuples():
                    identifier = str(uuid5(NAMESPACE_URL, f"{version}/{row.source_id}"))
                    people.append({"id": identifier, "dataset_sha256": version, "split": row.split})
                    histories.append(
                        {
                            "customer_id": identifier,
                            "credit_limit": row.credit_limit,
                            "defaulted": row.defaulted,
                        }
                    )
                    engineered.append(
                        {
                            "customer_id": identifier,
                            "features": {
                                name: features[row.Index][name] for name in FEATURE_COLUMNS
                            },
                        }
                    )
                    for month in range(1, 7):
                        months.append(
                            {
                                "customer_id": identifier,
                                "month_offset": month,
                                "bill_amount": getattr(row, f"bill_{month}"),
                                "payment_amount": getattr(row, f"payment_{month}"),
                                "repayment_status": getattr(row, f"status_{month}"),
                            }
                        )
                for table, values in [
                    (Customer, people),
                    (CreditHistory, histories),
                    (MonthlyRepayment, months),
                    (EngineeredFeatures, engineered),
                ]:
                    session.execute(insert(table), values)
        return {"dataset_sha256": version, "inserted": len(customers)}
    finally:
        engine.dispose()
