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

    def test_ambiguous_columns(self):
        with self.assertRaisesRegex(ValueError, "Cabeçalhos duplicados"):
            read(b"serie,data,valor,valor\nN,2024-02-29,1,100\n")
        for row in ("N,2024-02-29", "N,2024-02-29,10,5"):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "linha 2"):
                read(f"serie,data,valor\n{row}\n".encode())

    def test_extra_named_column_and_quoted_field(self):
        rows = read(b'serie,data,valor,nota\nN,2024-02-29,10,"a,b"\n')
        self.assertEqual(list(rows.values()), [10.])
