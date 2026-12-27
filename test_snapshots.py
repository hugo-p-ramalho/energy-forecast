import json
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from fastapi.testclient import TestClient

from api import create_app
from snapshots import activate


def daily_csv(path, count, series="estoque"):
    first = date(2025, 1, 1)
    rows = (f"{series},{first+timedelta(days=i)},{100+i%7}\n" for i in range(count))
    path.write_text("serie,data,valor\n" + "".join(rows), encoding="utf-8")


class SnapshotTest(unittest.TestCase):
    def test_refresh_failure_and_version(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "series.csv"
            store = root / "snapshots"
            manifest = store / "ativo.json"
            daily_csv(source, 120)
            version = activate(source, store, 0)["sha256"]
            daily_csv(source, 80)
            with self.assertRaisesRegex(ValueError, "retrocede"):
                activate(source, store, 0)
            self.assertIn(version, manifest.read_text())
            headers = {"X-API-Key": "test"}
            with patch.dict("os.environ", {"ENERGY_SNAPSHOT": str(manifest)}):
                with TestClient(create_app(key="test")) as client:
                    endpoint = "/v1/previsoes/lote"
                    query = {"series": ["estoque", "estoque"]}
                    self.assertEqual(client.post(endpoint, json=query).status_code, 401)
                    response = client.post(endpoint, headers=headers, json=query).json()
                    self.assertEqual(len(response["previsoes"]), 2)
                    previous = response["previsoes"][0]
                    self.assertTrue(previous["desatualizada"])
                    self.assertEqual(previous["versao_dados"], version)
                    daily_csv(source, 200)
                    next_version = activate(source, store, 0)["sha256"]
                    new = client.get("/v1/previsoes/estoque", headers=headers).json()
                    self.assertEqual(new["versao_dados"], next_version)
                    self.assertLessEqual(new["previsao"][0]["inferior"],
                                         new["previsao"][0]["superior"])
                    original = manifest.read_text()
                    corrupt = json.loads(original)
                    corrupt["series"]["estoque"]["previsao"][0]["data"] = "invalido"
                    manifest.write_text(json.dumps(corrupt))
                    bad = client.get("/v1/previsoes/estoque", headers=headers)
                    self.assertEqual(bad.status_code, 200)
                    self.assertEqual(bad.json()["versao_dados"], next_version)
                    self.assertFalse(bad.json()["atualizacao_ok"])
                    manifest.write_text("{")
                    response = client.post(endpoint, headers=headers, json=query).json()
                    self.assertEqual(response["previsoes"][0]["versao_dados"], next_version)
                    self.assertFalse(response["previsoes"][0]["atualizacao_ok"])
                    self.assertEqual(client.get("/health").json(), {"status":"degradado"})
                    restored = manifest.with_suffix(".restaurado")
                    restored.write_text(original)
                    restored.replace(manifest)
                    self.assertEqual(client.get("/health").json(), {"status":"ok"})
