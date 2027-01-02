"""Reconstruct the labels Pomo could have used on a training date."""

import pandas as pd


def first_confirmation_times(transactions: pd.DataFrame, confirmations: pd.DataFrame) -> pd.DataFrame:
    """Find the earliest report per category for each score's inclusive 48-hour window."""
    scores = transactions[["TransactionID", "CustomerID", "TransactionTimestamp"]]
    reports = confirmations[[
        "CustomerID", "TransactionTimestamp", "FraudTypePrimary", "ConfirmationReceivedAt"
    ]].rename(columns={"TransactionTimestamp": "TransferTime"})

    pairs = scores.merge(reports, on="CustomerID", how="inner")
    age = pairs["TransactionTimestamp"] - pairs["TransferTime"]
    matches = pairs[age.between(pd.Timedelta(0), pd.Timedelta(hours=48))]

    times = scores.set_index("TransactionID")
    if not times.index.is_unique:
        raise ValueError("Expected one score per transaction ID")
    fraud = matches[matches["FraudTypePrimary"] == "CONFIRMED_FRAUD"]
    scam = matches[matches["FraudTypePrimary"] == "SCAM"]
    times["FraudConfirmedAt"] = fraud.groupby("TransactionID")["ConfirmationReceivedAt"].min()
    times["ScamConfirmedAt"] = scam.groupby("TransactionID")["ConfirmationReceivedAt"].min()
    return times


def training_labels(times: pd.DataFrame, fit_date: pd.Timestamp, wait_days: int) -> pd.DataFrame:
    """Use transactions before the wait and reports received strictly before the fit."""
    if wait_days < 0:
        raise ValueError("wait_days must be nonnegative")
    train_before = fit_date - pd.Timedelta(days=wait_days)
    train = times[times["TransactionTimestamp"] < train_before]
    labels = pd.DataFrame(index=train.index)
    for target, column in [("IsFraud", "FraudConfirmedAt"), ("IsScam", "ScamConfirmedAt")]:
        received = train[column]
        known_at_score = received <= train["TransactionTimestamp"]
        confirmed_by_fit = received < fit_date
        labels[target] = confirmed_by_fit.astype("Int8").mask(known_at_score)
    return labels
