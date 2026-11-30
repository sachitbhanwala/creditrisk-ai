"""Canonical feature contract shared by the trainer, API and model documentation."""

LIMIT = "credit_limit"
BILLS = [f"bill_{month}" for month in range(1, 7)]
PAYMENTS = [f"payment_{month}" for month in range(1, 7)]
STATUSES = [f"status_{month}" for month in range(1, 7)]
INPUT_COLUMNS = [LIMIT, *BILLS, *PAYMENTS, *STATUSES]
DEMOGRAPHICS = ["sex", "education", "marriage", "age"]
TARGET = "defaulted"

FEATURES = {
    "credit_limit": ("Credit limit", LIMIT, "Original limit in NT dollars", "(0, ∞)"),
    "credit_utilization": (
        "Latest utilization",
        f"{BILLS[0]}, {LIMIT}",
        "max(latest bill, 0) / credit limit",
        "[0, ∞)",
    ),
    "average_bill": (
        "Average monthly bill",
        ", ".join(BILLS),
        "Mean reported statement balance in NT dollars",
        "Unbounded",
    ),
    "average_payment": (
        "Average monthly payment",
        ", ".join(PAYMENTS),
        "Mean reported payment in NT dollars",
        "[0, ∞)",
    ),
    "payment_to_bill": (
        "Payment-to-bill ratio",
        "Bills and payments, months 1–6",
        "Sum of payments / sum of positive bills across observed pairs",
        "[0, ∞)",
    ),
    "delayed_months": (
        "Delayed repayment months",
        ", ".join(STATUSES),
        "Count of reported repayment statuses greater than zero",
        "[0, 6]",
    ),
    "maximum_delay": (
        "Maximum repayment delay",
        ", ".join(STATUSES),
        "Highest reported status, floored at zero",
        "[0, 8]",
    ),
    "recent_status": (
        "Latest repayment status",
        STATUSES[0],
        "Most recent reported UCI repayment status code",
        "[-2, 8]",
    ),
    "recent_delayed_months": (
        "Recent delayed months",
        ", ".join(STATUSES[:3]),
        "Count of positive statuses in months 1–3",
        "[0, 3]",
    ),
    "outstanding_balance": (
        "Estimated latest unpaid balance",
        f"{BILLS[0]}, {PAYMENTS[0]}",
        "max(latest bill − latest payment, 0), in NT dollars",
        "[0, ∞)",
    ),
    "payment_consistency": (
        "Payment consistency",
        ", ".join(PAYMENTS),
        "Observed fraction of months with a positive payment",
        "[0, 1]",
    ),
    "bill_volatility": (
        "Bill amount volatility",
        ", ".join(BILLS),
        "Population standard deviation of observed bills",
        "[0, ∞)",
    ),
    "repayment_trend": (
        "Repayment trend",
        ", ".join(PAYMENTS),
        "Mean payment in months 1–3 minus mean in months 4–6",
        "Unbounded",
    ),
    "utilization_trend": (
        "Utilization trend",
        "Bills, months 1–6, and credit limit",
        "Mean positive balance in months 1–3 minus months 4–6, divided by limit",
        "Unbounded",
    ),
    "missed_payment_months": (
        "Months with missed payments",
        "Bills, payments and statuses, months 1–6",
        "Count of months with a positive bill, zero payment and positive status",
        "[0, 6]",
    ),
    "average_status": (
        "Average historical repayment status",
        ", ".join(STATUSES),
        "Mean observed repayment status code",
        "[-2, 8]",
    ),
}
FEATURE_COLUMNS = list(FEATURES)


def feature_dictionary() -> list[dict[str, str]]:
    return [
        {
            "name": name,
            "label": label,
            "source": source,
            "formula": formula,
            "dtype": "float64",
            "range": bounds,
        }
        for name, (label, source, formula, bounds) in FEATURES.items()
    ]
