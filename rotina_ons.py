"""Coleta diária e avaliação das emissões arquivadas."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from shutil import copyfile

from acompanhar_ons import BRT, collect, score
from series import read
from snapshots import load_snapshot


def run(directory):
    year = datetime.now(BRT).year
    bundle = collect(range(year-2, year+1), directory, delay=1)
    # Score against the shared availability cutoff of this observation vintage.
    raw = (directory/"originais"/f"{bundle['sha256']}.csv").read_bytes()
    actual = read(raw)
    as_of = min(datetime.fromisoformat(row["ultimo_observado"]).date()
                for row in bundle["series"].values())
    manifests = sorted((directory/"versoes").glob("*.json"))
    report = score((load_snapshot(path) for path in manifests), actual, as_of)
    return dict(versao=bundle["sha256"], importado_em=bundle["importado_em"],
                manifestos=len(manifests), pontuacao=report)


def stage_artifact(directory, destination, report):
    """Mantém uma janela limitada no cache transferido entre execuções."""
    def copy(relative):
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(directory / relative, target)

    copy(Path("ativo.json"))
    manifests = sorted((directory/"versoes").glob("*.json"))[-30:]
    receipts = sorted((directory/"coletas").glob("*.json"))[-30:]
    for entry in manifests + receipts:
        copy(entry.relative_to(directory))
    for entry in receipts[-2:]:
        receipt = json.loads(entry.read_text())
        copy(Path("originais") / f"{receipt['normalizado']}.csv")
        for source in receipt["fontes"]:
            copy(Path("fontes-ons") / f"{source['sha256']}.csv")
    (destination/"avaliacao.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--diretorio", required=True, type=Path)
    cli.add_argument("--artefato", type=Path)
    args = cli.parse_args()
    report = run(args.diretorio)
    if args.artefato:
        stage_artifact(args.diretorio, args.artefato, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
