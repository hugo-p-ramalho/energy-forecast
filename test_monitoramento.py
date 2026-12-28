from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from acompanhar_ons import score
from arquivar_relatorio import archive


class MonitoringTest(unittest.TestCase):
    def test_interval_review_requires_enough_cases_and_tracks_width(self):
        start = date(2026, 1, 1)
        actual, versions = {}, []
        for i in range(30):
            issued = start+timedelta(days=i)
            target = issued+timedelta(days=1)
            stamp = f"{issued}T12:00:00+00:00"
            actual["N", target] = 11
            row = {"data": str(target), "valor": 9, "inferior": 8, "superior": 10}
            versions.append(dict(importado_em=stamp, series={"N": dict(
                gerado_em=stamp, atraso_dias=0, intervalo_nominal=.9,
                janela_calibracao_dias=90, previsao=[row])}))
        cutoff = max(day for _, day in actual)
        self.assertEqual(score(versions[:-1], actual, cutoff)["resultados"][0]["estado_faixa"],
                         "amostra_insuficiente")
        result = score(versions, actual, cutoff)["resultados"][0]
        self.assertEqual(result["estado_faixa"], "revisar_cobertura")
        self.assertEqual(result["largura_media"], 2)
        self.assertEqual(result["cobertura"], 0)

    def test_archive_is_idempotent_and_refuses_overwrite(self):
        with TemporaryDirectory() as work:
            staged, dest = Path(work)/"input", Path(work)/"archive"
            (staged/"versoes").mkdir(parents=True)
            (staged/"versoes"/"snapshot.json").write_text("{}")
            (staged/"avaliacao.json").write_text("{}")
            (staged/"resumo.md").write_text("# Resumo")
            archive(staged, dest, "10-1")
            archive(staged, dest, "10-1")
            self.assertEqual((dest/"relatorios/10-1/resumo.md").read_text(), "# Resumo")
            (staged/"avaliacao.json").write_text('{"novo": true}')
            with self.assertRaises(ValueError):
                archive(staged, dest, "10-1")
