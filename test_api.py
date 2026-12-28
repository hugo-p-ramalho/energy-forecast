from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient

from api import create_app


class ApiTest(unittest.TestCase):
    def test_custom_snapshot_and_authentication(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "serie.csv"
            first = date(2025, 1, 1)
            lines = [f"estoque,{first+timedelta(days=i)},{100+i%7}" for i in range(120)]
            path.write_text("serie,data,valor\n" + "\n".join(lines), encoding="utf-8")
            with TestClient(create_app(path, delay=1, key="test")) as client:
                endpoint = "/v1/previsoes/estoque"
                self.assertEqual(client.get(endpoint).status_code, 401)
                headers = {"X-API-Key": "test"}
                body = client.get(endpoint, headers=headers).json()
                self.assertEqual(body["serie"], "estoque")
                self.assertEqual(body["ultimo_observado"], str(first+timedelta(days=119)))
                self.assertEqual(len(body["previsao"]), 7)
                self.assertTrue(all("referencia_semanal" in item for item in body["previsao"]))
                self.assertEqual(body["previsao"][0]["data"], str(first+timedelta(days=121)))
                self.assertEqual(body, client.get(endpoint, headers=headers).json())
                self.assertEqual(client.get("/v1/previsoes/unknown", headers=headers).status_code, 404)
                self.assertEqual(client.get("/painel/").status_code, 200)
