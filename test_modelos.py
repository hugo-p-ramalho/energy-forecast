from datetime import date, timedelta
import unittest

from modelos import features, sample, validation_dates


class ModelTest(unittest.TestCase):
    def test_cutoff_all_horizons(self):
        first = date(2026, 1, 1)
        for delay in (0, 1):
            known = first - timedelta(days=delay+1)
            history = {known-timedelta(days=i): i for i in range(45)}
            for step in range(7):
                x = features(history, first, first+timedelta(days=step), delay)
                self.assertEqual(x[0], 0)
                self.assertEqual(x[-1], step+1)

    def test_validation_cutoff_respects_availability(self):
        self.assertEqual(validation_dates(1)[1], date(2025, 12, 30))

    def test_training_labels_stay_in_window(self):
        first = date(2025, 2, 1)
        values = {first+timedelta(days=i): i for i in range(-40,20)}
        _, y, _ = sample(values, first, first+timedelta(days=7), 1)
        self.assertEqual(len(y), 14)
        self.assertEqual(max(y), 7)
