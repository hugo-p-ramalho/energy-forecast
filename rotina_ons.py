"""Coleta diária e avaliação das emissões arquivadas."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from shutil import copyfile

from acompanhar_ons import BRT, collect, revisions, score
from series import read
from snapshots import load_snapshot


def run(directory):
    year = datetime.now(BRT).year
    current = directory / "ativo.json"
    previous = load_snapshot(current) if current.exists() else None
    bundle = collect(range(year-2, year+1), directory, delay=1)
    # Score against the shared availability cutoff of this observation vintage.
    raw = (directory/"originais"/f"{bundle['sha256']}.csv").read_bytes()
    actual = read(raw)
    as_of = min(datetime.fromisoformat(row["ultimo_observado"]).date()
                for row in bundle["series"].values())
    manifests = sorted((directory/"versoes").glob("*.json"))
    report = score((load_snapshot(path) for path in manifests), actual, as_of)
    comparison = None
    if previous:
        path = directory/"originais"/f"{previous['sha256']}.csv"
        if path.is_file():
            comparison = revisions(read(path.read_bytes()), actual)
    return dict(versao=bundle["sha256"], importado_em=bundle["importado_em"],
                manifestos=len(manifests), revisao_desde_coleta_anterior=comparison,
                pontuacao=report)


def markdown_summary(report):
    scorecard = report["pontuacao"]
    lines = ["## Energy Forecast · acompanhamento do ONS", "",
             f"Última observação comum: **{scorecard['observado_ate']}**.",
             f"Manifestos consultados: **{report['manifestos']}**.", ""]
    revision = report["revisao_desde_coleta_anterior"]
    if revision is not None:
        lines += [f"Revisões acima da tolerância: **{revision['revisados']}** de "
                  f"**{revision['pares_comuns']}** observações em comum.", ""]
    rows = scorecard["resultados"]
    if not rows:
        lines.append("Ainda não há observações posteriores à emissão para pontuar.")
    else:
        paired = sum(row["n_pareado"] for row in rows)
        alerts = sum(row["estado_faixa"] == "revisar_cobertura" for row in rows)
        limited = sum(row["estado_faixa"] == "amostra_insuficiente" for row in rows)
        lines += [f"Casos avaliados: **{sum(row['n'] for row in rows)}**. "
                  f"Comparações pareadas com referência semanal: **{paired}**.",
                  f"Grupos abaixo do critério de cobertura: **{alerts}**. "
                  f"Grupos com amostra insuficiente: **{limited}**.",
                  "", "Veja avaliacao.json para MAE, viés e cobertura por série e horizonte."]
    return "\n".join(lines) + "\n"


def stage_artifact(directory, destination, report):
    """Mantém uma janela limitada no cache transferido entre execuções."""
    def copy(relative):
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        copyfile(directory / relative, target)

    copy(Path("ativo.json"))
    manifests = sorted((directory/"versoes").glob("*.json"))[-90:]
    receipts = sorted((directory/"coletas").glob("*.json"))[-90:]
    for entry in manifests + receipts:
        copy(entry.relative_to(directory))
    for entry in receipts[-2:]:
        receipt = json.loads(entry.read_text())
        copy(Path("originais") / f"{receipt['normalizado']}.csv")
        for source in receipt["fontes"]:
            copy(Path("fontes-ons") / f"{source['sha256']}.csv")
    (destination/"resumo.md").write_text(markdown_summary(report), encoding="utf-8")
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
