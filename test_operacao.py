from datetime import date
import unittest

from acompanhar_ons import revisions, score
from avaliar_calendario import easter, flags


class OperationsTest(unittest.TestCase):
    def test_score_ignores_hindsight_and_duplicates(self):
        issued = "2026-01-02T12:00:00+00:00"
        series = {"gerado_em": issued, "atraso_dias": 1, "previsao": [
            {"data": "2026-01-02", "valor": 40},
            {"data": "2026-01-03", "valor": 4, "inferior": 2, "superior": 6},
            {"data": "2026-01-04", "valor": 6},
        ]}
        bundle = {"series": {"N": series}, "importado_em": issued}
        actual = {("N", date(2026, 1, 3)): 5, ("N", date(2026, 1, 4)): 7}
        result = score([bundle, bundle], actual, date(2026, 1, 3))
        self.assertEqual(result["resultados"][0]["mae"], 1)
        self.assertEqual(result["resultados"][0]["cobertura"], 1)
        self.assertEqual(result["excluidos"], {"alvo_anterior_ou_no_dia_da_emissao": 1,
                                              "sem_observacao": 1, "emissao_diaria_repetida": 3})

    def test_revisions_and_calendar(self):
        today = date(2026, 4, 5)
        self.assertEqual(easter(2026), today)
        self.assertEqual(flags(date(2026, 4, 3)), (0, 1))
        self.assertEqual(flags(date(2026, 12, 25)), (1, 0))
        self.assertEqual(revisions({("N", today): 3}, {("N", today): 5})["revisao_absoluta_media"], 2)
