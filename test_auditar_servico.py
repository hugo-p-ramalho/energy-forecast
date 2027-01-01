import unittest
from datetime import timedelta
from unittest.mock import patch

from auditar_servico import ORIGINS, audit, interval_score


class AuditTest(unittest.TestCase):
    def setUp(self):
        self.records = {(name, first + timedelta(days=i)): 100.
                        for name in ("N", "SE") for first in ORIGINS for i in range(-2, 7)}

    def test_missing_cutoff_or_target_fails_before_fit(self):
        for offset in (-2, -1, 0, 6):
            with self.subTest(offset=offset), patch("auditar_servico.forecasts") as fit:
                day = ORIGINS[-1] + timedelta(days=offset)
                records = self.records.copy()
                del records["SE", day]
                with self.assertRaisesRegex(ValueError, f"SE em {day}"):
                    audit(records)
                fit.assert_not_called()

    def test_insufficient_history_for_bands(self):
        first = ORIGINS[0]
        records = {("N", first + timedelta(days=i)): 100. for i in range(-80, 7)}
        with patch("auditar_servico.ORIGINS", [first]):
            with self.assertRaisesRegex(ValueError, f"Faixa ausente para N em {first}"):
                audit(records)

    def test_empty(self):
        with self.assertRaisesRegex(ValueError, "Nenhuma série"):
            audit({})

    def test_winkler(self):
        for value in (10, 12, 15):
            self.assertEqual(interval_score(10, 15, value, .9), 5)
        for value in (8, 17):
            self.assertAlmostEqual(interval_score(10, 15, value, .9), 45)
        for args in [(15, 10, 12, .9), (10, 15, 12, 1)]:
            with self.assertRaises(ValueError):
                interval_score(*args)

    def test_horizon_breakdown(self):
        first = ORIGINS[0]
        records = {("N", first + timedelta(days=i)): 100. for i in range(-200, 7)}
        records["N", first + timedelta(days=6)] = 102.
        with patch("auditar_servico.ORIGINS", [first]):
            reports = audit(records)
        for delay, report in reports.items():
            groups = report["por_horizonte"]
            self.assertEqual(len(groups), 7)
            self.assertEqual(groups[-1]["antecedencia_dias"], 7 + delay)
            self.assertEqual([g["cobertura"] for g in groups], [1]*6 + [0])
            self.assertAlmostEqual(groups[-1]["winkler_medio"], 40)
            self.assertAlmostEqual(report["winkler_medio"], 40/7)
