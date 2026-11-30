import csv
from io import StringIO

from pydantic import ValidationError

from backend.app.core.errors import ServiceError
from backend.app.schemas.predictions import Assessment
from ml.features.definitions import INPUT_COLUMNS, STATUSES


def parse_csv(payload: bytes, max_rows: int) -> tuple[list[tuple[int, Assessment]], list[dict]]:
    try:
        reader = csv.reader(StringIO(payload.decode("utf-8-sig"), newline=""), strict=True)
        header = next(reader, [])
        if len(header) != len(INPUT_COLUMNS) or set(header) != set(INPUT_COLUMNS):
            raise ServiceError(422, "invalid_csv_header", "CSV must use the exact template columns")
        valid, invalid = [], []
        for index, row in enumerate(reader, start=2):
            if index - 1 > max_rows:
                raise ServiceError(413, "too_many_rows", f"Upload at most {max_rows} data rows")
            if len(row) != len(header):
                invalid.append({"row": index, "errors": ["Unexpected number of columns"]})
                continue
            data = {}
            errors = []
            for key, raw in zip(header, row):
                value = raw.strip()
                try:
                    data[key] = (int(value) if key in STATUSES else float(value)) if value else None
                except (ValueError, OverflowError):
                    errors.append(f"{key}: expected a number")
            if not errors:
                try:
                    valid.append((index, Assessment.model_validate(data)))
                except ValidationError as exc:
                    for error in exc.errors(include_input=False, include_context=False):
                        errors.append(
                            f"{'.'.join(map(str, error['loc'])) or 'history'}: {error['msg']}"
                        )
            if errors:
                invalid.append({"row": index, "errors": errors})
        if not valid and not invalid:
            raise ServiceError(422, "empty_csv", "CSV contains no assessment rows")
        return valid, invalid
    except (UnicodeDecodeError, csv.Error) as exc:
        raise ServiceError(422, "malformed_csv", "Upload a valid UTF-8 CSV file") from exc
