import hashlib
import shutil
import ssl
import tempfile
import zipfile
from pathlib import Path
from urllib.request import urlopen

import pandas as pd

from ml.features.definitions import BILLS, DEMOGRAPHICS, LIMIT, PAYMENTS, STATUSES, TARGET

DATASET_URL = "https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip"
DATASET_PAGE = "https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients"
ARCHIVE_NAME = "uci-credit-card-default.zip"
WORKBOOK_NAME = "default of credit card clients.xls"
SOURCE_HEADERS = {
    "ID": "source_id",
    "LIMIT_BAL": LIMIT,
    "SEX": "sex",
    "EDUCATION": "education",
    "MARRIAGE": "marriage",
    "AGE": "age",
    **dict(zip(["PAY_0", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"], STATUSES)),
    **{f"BILL_AMT{i}": BILLS[i - 1] for i in range(1, 7)},
    **{f"PAY_AMT{i}": PAYMENTS[i - 1] for i in range(1, 7)},
    "default payment next month": TARGET,
}
SOURCE_COLUMNS = list(SOURCE_HEADERS.values())
MAX_BYTES = 20_000_000


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(raw_dir: Path, source_file: Path | None = None) -> Path:
    raw_dir.mkdir(parents=True, exist_ok=True)
    destination = raw_dir / ARCHIVE_NAME
    if destination.exists() and source_file is None:
        return destination
    with tempfile.NamedTemporaryFile(dir=raw_dir, delete=False) as temporary:
        scratch = Path(temporary.name)
        try:
            if source_file:
                with source_file.open("rb") as source:
                    shutil.copyfileobj(source, temporary)
            else:
                import certifi

                trust = ssl.create_default_context()
                trust.load_verify_locations(certifi.where())
                with urlopen(DATASET_URL, timeout=45, context=trust) as response:
                    temporary.write(response.read(MAX_BYTES + 1))
            temporary.flush()
            with zipfile.ZipFile(scratch) as archive:
                if (
                    scratch.stat().st_size > MAX_BYTES
                    or archive.getinfo(WORKBOOK_NAME).file_size > MAX_BYTES
                    or archive.namelist() != [WORKBOOK_NAME]
                    or archive.testzip()
                ):
                    raise ValueError("UCI archive failed integrity or size validation")
            scratch.replace(destination)
        finally:
            scratch.unlink(missing_ok=True)
    return destination


def load_archive(path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as archive:
        if archive.getinfo(WORKBOOK_NAME).file_size > MAX_BYTES:
            raise ValueError("UCI workbook exceeds size limit")
        with archive.open(WORKBOOK_NAME) as workbook:
            raw = pd.read_excel(workbook, header=1, engine="xlrd")
    if list(raw.columns) != list(SOURCE_HEADERS):
        raise ValueError("Unexpected UCI workbook columns or column order")
    return raw.rename(columns=SOURCE_HEADERS)


def subgroup_values(frame: pd.DataFrame) -> pd.DataFrame:
    return frame[DEMOGRAPHICS].assign(
        education=frame["education"].where(frame["education"].isin([1, 2, 3]), "other"),
        marriage=frame["marriage"].where(frame["marriage"].isin([1, 2, 3]), "unknown"),
        age=pd.cut(
            frame["age"],
            [0, 29, 44, 59, float("inf")],
            labels=["under 30", "30–44", "45–59", "60+"],
        ),
    )
