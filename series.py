"""Importação validada de séries diárias, com adaptador ONS."""
import argparse
import csv
from datetime import date, timedelta
import hashlib
import io
import json
import math
from pathlib import Path

ONS = ("id_subsistema", "din_instante", "val_cargaenergiamwmed")
STANDARD = ("serie", "data", "valor")


def read(raw, source="csv"):
    columns = ONS if source == "ons" else STANDARD
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")),
                          delimiter=";" if source == "ons" else ",")
    headers = rows.fieldnames or ()
    if len(headers) != len(set(headers)):
        raise ValueError("Cabeçalhos duplicados")
    if not set(columns) <= set(headers):
        raise ValueError("Cabeçalhos incompatíveis")
    values = {}
    for row in rows:
        if None in row or None in row.values():
            raise ValueError(f"Quantidade de campos incompatível na linha {rows.line_num}")
        group, stamp, amount = (row[key] for key in columns)
        day = date.fromisoformat(stamp)
        value = float(amount)
        if not group.strip() or day.isoformat() != stamp or not math.isfinite(value):
            raise ValueError("Série, data ou valor inválido")
        key = group, day
        if key in values or source == "ons" and value < 0:
            raise ValueError("Observação duplicada ou carga negativa")
        values[key] = value
    if not values:
        raise ValueError("Arquivo sem observações")
    return values


def prepare(files, source):
    combined, snapshots = {}, []
    for path in files:
        raw = path.read_bytes()
        rows = read(raw, source)
        if combined.keys() & rows.keys():
            raise ValueError("Arquivos têm observações sobrepostas")
        combined.update(rows)
        snapshots.append(dict(arquivo=path.name, sha256=hashlib.sha256(raw).hexdigest(),
                              linhas=len(rows)))
    groups = {}
    for group, day in sorted(combined):
        groups.setdefault(group, []).append(day)
    if not groups:
        raise ValueError("Forneça ao menos um arquivo")
    coverage = {}
    for group, days in groups.items():
        start, end = days[0], days[-1]
        missing = [(start + timedelta(days=i)).isoformat()
                   for i in range((end-start).days+1)
                   if (group, start + timedelta(days=i)) not in combined]
        coverage[group] = dict(inicio=start.isoformat(), fim=end.isoformat(),
                               linhas=len(days), lacunas=missing)
    return combined, dict(fontes=snapshots, cobertura=coverage)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--fonte", choices=["ons", "csv"], default="csv")
    cli.add_argument("--saida", type=Path, required=True)
    cli.add_argument("arquivos", nargs="+", type=Path)
    args = cli.parse_args()
    series, report = prepare(args.arquivos, args.fonte)
    with args.saida.open("x", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(STANDARD)
        writer.writerows((group, day.isoformat(), value)
                         for (group, day), value in sorted(series.items()))
    print(json.dumps(report, indent=2))
