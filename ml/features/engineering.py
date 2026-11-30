"""Pure, deterministic financial transformations. Month 1 is the latest."""

import numpy as np
import pandas as pd

from ml.features.definitions import BILLS, FEATURE_COLUMNS, LIMIT, PAYMENTS, STATUSES


def safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return numerator.div(denominator.where(denominator.gt(0))).replace([np.inf, -np.inf], np.nan)


def engineer(raw: pd.DataFrame) -> pd.DataFrame:
    limit = raw[LIMIT].astype(float)
    limit = limit.where(np.isfinite(limit) & limit.gt(0))
    bills = raw[BILLS].astype(float).replace([np.inf, -np.inf], np.nan)
    payments = raw[PAYMENTS].astype(float).replace([np.inf, -np.inf], np.nan)
    payments = payments.where(payments.ge(0))
    statuses = raw[STATUSES].astype(float)
    statuses = statuses.where(statuses.ge(-2) & statuses.le(8) & statuses.mod(1).eq(0))
    positive_bills = bills.clip(lower=0)
    paired_bills = positive_bills.where(payments.notna().to_numpy())
    paired_payments = payments.where(bills.notna().to_numpy())
    delayed = statuses.gt(0)
    observed_missed = bills.notna() & payments.notna().to_numpy() & statuses.notna().to_numpy()
    missed = bills.gt(0) & payments.eq(0).to_numpy() & delayed.to_numpy()
    recent_status = statuses.iloc[:, :3]
    return pd.DataFrame(
        {
            "credit_limit": limit,
            "credit_utilization": safe_ratio(positive_bills.iloc[:, 0], limit),
            "average_bill": bills.mean(axis=1),
            "average_payment": payments.mean(axis=1),
            "payment_to_bill": safe_ratio(
                paired_payments.sum(axis=1, min_count=1), paired_bills.sum(axis=1, min_count=1)
            ),
            "delayed_months": delayed.sum(axis=1).where(statuses.notna().any(axis=1)),
            "maximum_delay": statuses.max(axis=1).clip(lower=0),
            "recent_status": statuses.iloc[:, 0],
            "recent_delayed_months": delayed.iloc[:, :3]
            .sum(axis=1)
            .where(recent_status.notna().any(axis=1)),
            "outstanding_balance": (bills.iloc[:, 0] - payments.iloc[:, 0]).clip(lower=0),
            "payment_consistency": safe_ratio(payments.gt(0).sum(axis=1), payments.count(axis=1)),
            "bill_volatility": bills.std(axis=1, ddof=0),
            "repayment_trend": payments.iloc[:, :3].mean(axis=1)
            - payments.iloc[:, 3:].mean(axis=1),
            "utilization_trend": safe_ratio(
                positive_bills.iloc[:, :3].mean(axis=1) - positive_bills.iloc[:, 3:].mean(axis=1),
                limit,
            ),
            "missed_payment_months": missed.sum(axis=1).where(observed_missed.any(axis=1)),
            "average_status": statuses.mean(axis=1),
        },
        index=raw.index,
    )[FEATURE_COLUMNS].astype(float)
