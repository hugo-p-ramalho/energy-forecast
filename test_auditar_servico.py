import unittest
from datetime import timedelta
from unittest.mock import patch

from auditar_servico import ORIGINS, audit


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
