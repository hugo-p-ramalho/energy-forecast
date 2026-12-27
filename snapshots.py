"""Validação, arquivamento e ativação atômica de versões."""
import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from servico import forecasts


def load_snapshot(path):
    bundle = json.loads(path.read_text(encoding="utf-8"))
    if bundle["schema"] != 1 or not bundle["series"]:
        raise ValueError("Snapshot sem séries ou com esquema incompatível")
    datetime.fromisoformat(bundle["importado_em"])
    for name, row in bundle["series"].items():
        date.fromisoformat(row["ultimo_observado"])
        if row["serie"] != name or len(row["previsao"]) != 7:
            raise ValueError("Série do snapshot inválida")
    return bundle


def activate(csv, directory, delay):
    directory.mkdir(parents=True, exist_ok=True)
    raw = csv.read_bytes()
    digest = sha256(raw).hexdigest()
    current = directory / "ativo.json"
    previous = load_snapshot(current) if current.exists() else None
    series = forecasts(raw, delay)
    if previous:
        for name, row in previous["series"].items():
            if name not in series or series[name]["ultimo_observado"] < row["ultimo_observado"]:
                raise ValueError(f"Atualização remove ou retrocede a série {name}")
    bundle = dict(schema=1, importado_em=datetime.now(timezone.utc).isoformat(),
                  sha256=digest, series=series)
    history = directory / "originais"
    history.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as source:
        source.write(raw)
    staged_source = Path(source.name)
    staged_source.replace(history / f"{digest}.csv")
    manifests = directory / "versoes"
    manifests.mkdir(exist_ok=True)
    timestamp = datetime.fromisoformat(bundle["importado_em"]).strftime("%Y%m%dT%H%M%S%fZ")
    serialized = json.dumps(bundle, allow_nan=False)
    (manifests / f"{timestamp}-{digest}.json").write_text(serialized, encoding="utf-8")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                     delete=False) as target:
        target.write(serialized)
    Path(target.name).replace(current)
    return bundle


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("csv", type=Path)
    cli.add_argument("--diretorio", type=Path, required=True)
    cli.add_argument("--atraso", type=int, choices=(0, 1), default=0)
    args = cli.parse_args()
    result = activate(args.csv, args.diretorio, args.atraso)
    print(result["sha256"], result["importado_em"])
