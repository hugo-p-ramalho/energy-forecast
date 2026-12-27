import unittest
from pathlib import Path

from series import prepare, read


class SeriesTest(unittest.TestCase):
    def test_custom_and_gap(self):
        rows, report = prepare([Path("exemplo.csv")], "csv")
        self.assertEqual(len(rows), 2)
        self.assertEqual(report["cobertura"]["estoque"]["lacunas"], ["2025-01-02"])

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            prepare([Path("exemplo.csv")]*2, "csv")

    def test_invalid_values(self):
        for value in ("NaN", "inf"):
            with self.assertRaises(ValueError):
                read(f"serie,data,valor\na,2024-02-29,{value}\n".encode())

    def test_ons_header(self):
        rows = read(b"id_subsistema;din_instante;val_cargaenergiamwmed\nN;2024-02-29;10\n",
                    "ons")
        self.assertEqual(list(rows.values()), [10.])
