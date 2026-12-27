from datetime import date, timedelta
import unittest

from forecast import evaluate, predict


class ForecastTest(unittest.TestCase):
    def setUp(self):
        self.start = date(2024, 1, 1)
        self.values = {self.start + timedelta(days=i): i % 7 for i in range(70)}

    def test_weekly_prediction_never_requires_future(self):
        origin = self.start + timedelta(days=35)
        past = {day: value for day, value in self.values.items() if day <= origin}
        for h in range(1, 8):
            self.assertEqual(predict(past, origin, h, "media_4_semanas"), h % 7)

    def test_delay_preserves_weekday(self):
        rows = {("x", day): value for day, value in self.values.items()}
        result = evaluate(rows, self.start + timedelta(days=35), self.start + timedelta(days=55), 1)
        self.assertEqual(result["x"]["origens"], 15)
        self.assertEqual(result["x"]["metricas"]["semana_anterior"]["mae"], 0)
