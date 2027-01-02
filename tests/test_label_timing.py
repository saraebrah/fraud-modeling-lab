import unittest

import pandas as pd

from src.label_timing import first_confirmation_times, training_labels


class LabelTimingTests(unittest.TestCase):
    def setUp(self):
        self.transactions = pd.DataFrame({
            "TransactionID": ["incoming", "outgoing", "boundary", "other"],
            "CustomerID": ["A", "A", "A", "B"],
            "TransactionTimestamp": pd.to_datetime([
                "2026-09-19 11:00", "2026-09-21 11:00", "2026-09-24 00:00", "2026-09-21 11:00",
            ]),
        })
        self.reports = pd.DataFrame({
            "CustomerID": ["A", "A", "A"],
            "FraudTypePrimary": ["CONFIRMED_FRAUD", "SCAM", "SCAM"],
            "TransactionTimestamp": pd.to_datetime([
                "2026-09-19 11:00", "2026-09-21 09:00", "2026-09-21 10:00",
            ]),
            "ConfirmationReceivedAt": pd.to_datetime([
                "2026-10-07 08:00", "2026-09-22 08:00", "2026-09-21 11:00",
            ]),
        })
        self.october = pd.Timestamp("2026-10-01")

    def test_inclusive_window_and_first_report_in_each_category(self):
        times = first_confirmation_times(self.transactions, self.reports)
        labels = training_labels(times, pd.Timestamp("2026-10-15"), 7)
        self.assertEqual(labels["IsFraud"].tolist(), [1, 1, 0, 0])
        self.assertEqual(labels.loc["incoming", "IsScam"], 0)
        # A report exactly at scoring time skips that model, even with a later report.
        self.assertTrue(pd.isna(labels.loc["outgoing", "IsScam"]))

    def test_earlier_fit_uses_only_available_reports_and_excludes_wait(self):
        times = first_confirmation_times(self.transactions, self.reports)
        labels = training_labels(times, self.october, 7)
        self.assertEqual(labels.index.tolist(), ["incoming", "outgoing", "other"])
        self.assertEqual(labels["IsFraud"].tolist(), [0, 0, 0])
        self.assertTrue(training_labels(times, self.october, 14).empty)

    def test_report_at_fit_time_is_too_late_for_that_fit(self):
        self.reports.loc[0, "ConfirmationReceivedAt"] = self.october
        times = first_confirmation_times(self.transactions, self.reports)
        earlier = self.reports[self.reports["ConfirmationReceivedAt"] < self.october]
        limited = first_confirmation_times(self.transactions, earlier)
        pd.testing.assert_frame_equal(
            training_labels(times, self.october, 7),
            training_labels(limited, self.october, 7),
        )
