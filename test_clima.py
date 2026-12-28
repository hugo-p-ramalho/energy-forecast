from datetime import date
import json
import unittest

from clima import LEADS, daily_forecasts, temperature_available


class ClimateTest(unittest.TestCase):
    def test_lead_selection_uses_expected_horizon(self):
        first = date(2026, 12, 1)
        hourly = {"time": [f"2026-12-01T{i:02d}:00" for i in range(24)]}
        hourly.update({key: [h] * 24 for h, key in enumerate(LEADS, 1)})
        data = daily_forecasts(json.dumps({"utc_offset_seconds": -10800, "hourly": hourly}).encode())
        self.assertEqual(temperature_available(first, first, data), 1)
        self.assertEqual(data[first, 7], 7)
        hourly[LEADS[0]][3] = None
        data = daily_forecasts(json.dumps({"utc_offset_seconds": -10800, "hourly": hourly}).encode())
        self.assertNotIn((first, 1), data)
