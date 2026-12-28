"""Coleta datada do ONS e verificação de previsões arquivadas."""
import argparse
from collections import defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.request import urlopen

from series import STANDARD, prepare, read

BASE = "https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/carga_energia_di/"
BRT = timezone(timedelta(hours=-3))
SYSTEMS = {"N", "NE", "S", "SE"}
MIN_INTERVAL_CASES = 30
COVERAGE_TOLERANCE = .05


def collect(years, directory, delay, calibration_days=90):
    from snapshots import activate

    with TemporaryDirectory() as work:
        files, receipts = [], []
        for year in sorted(set(years)):
            url = f"{BASE}CARGA_ENERGIA_{year}.csv"
            filename = Path(work) / f"energy{year}.csv"
            with urlopen(url, timeout=30) as response:
                raw = response.read(4_000_001)
            if len(raw) > 4_000_000:
                raise ValueError("CSV do ONS excede o limite esperado")
            filename.write_bytes(raw)
            receipts.append({"url":url, "coletado_em":datetime.now(timezone.utc).isoformat(),
                             "sha256":sha256(raw).hexdigest()})
            files.append(filename)
        rows, report = prepare(files, "ons")
        if set(report["cobertura"]) != SYSTEMS:
            raise ValueError("A coleta precisa dos quatro subsistemas")
        if any(group["lacunas"] for group in report["cobertura"].values()):
            raise ValueError("A coleta possui lacunas")
        normalized = Path(work) / "normalizado.csv"
        with normalized.open("w", encoding="utf-8", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(STANDARD)
            writer.writerows((system, day, value) for (system, day), value in sorted(rows.items()))
        raw_archive = directory / "fontes-ons"
        raw_archive.mkdir(parents=True, exist_ok=True)
        for filename, item in zip(files, receipts):
            archival = raw_archive / f"{item['sha256']}.csv"
            if not archival.exists():
                with NamedTemporaryFile(dir=raw_archive, delete=False) as staged:
                    staged.write(filename.read_bytes())
                Path(staged.name).replace(archival)
        bundle = activate(normalized, directory, delay, calibration_days=calibration_days)
        receipts_path = directory / "coletas"
        receipts_path.mkdir(exist_ok=True)
        timestamp = datetime.fromisoformat(bundle["importado_em"]).strftime("%Y%m%dT%H%M%S%fZ")
        with (receipts_path / f"{timestamp}.json").open("x", encoding="utf-8") as receipt:
            json.dump(dict(fontes=receipts, normalizado=bundle["sha256"], cobertura=report["cobertura"]),
                      receipt, ensure_ascii=False, indent=2)
        return bundle


def score(versions, actual, observed_until):
    """Avalia cada série e horizonte apenas para alvos posteriores à emissão."""
    groups = defaultdict(list)
    skipped = defaultdict(int)
    unique = set()
    for bundle in sorted(versions, key=lambda row: datetime.fromisoformat(row["importado_em"])):
        for name, series in bundle["series"].items():
            issued = datetime.fromisoformat(series["gerado_em"]).astimezone(BRT).date()
            delay = series["atraso_dias"]
            key = (name, delay, issued)
            if key in unique:
                skipped["emissao_diaria_repetida"] += len(series["previsao"])
                continue
            unique.add(key)
            for horizon, row in enumerate(series["previsao"], 1):
                target = date.fromisoformat(row["data"])
                if target <= issued:
                    skipped["alvo_anterior_ou_no_dia_da_emissao"] += 1
                    continue
                if target > observed_until or (name, target) not in actual:
                    skipped["sem_observacao"] += 1
                    continue
                value = actual[name, target]
                lower, upper = row.get("inferior"), row.get("superior")
                reference = row.get("referencia_semanal")
                nominal = series.get("intervalo_nominal")
                window = series.get("janela_calibracao_dias")
                groups[name, delay, horizon, (target-issued).days, nominal or 0., window or 0].append((
                    row["valor"]-value,
                    None if lower is None or upper is None else lower <= value <= upper,
                    None if reference is None else abs(reference-value),
                    None if lower is None or upper is None else upper-lower,
                ))
    results = []
    for (name, delay, horizon, lead, nominal, window), cases in sorted(groups.items()):
        checks = [inside for _, inside, _, _ in cases if inside is not None]
        widths = [width for _, _, _, width in cases if width is not None]
        coverage = mean(checks) if checks else None
        if not checks or not nominal:
            state = "sem_faixa_ou_nominal"
        elif len(checks) < MIN_INTERVAL_CASES:
            state = "amostra_insuficiente"
        elif coverage < nominal-COVERAGE_TOLERANCE:
            state = "revisar_cobertura"
        else:
            state = "acompanhar"
        pairs = [(abs(error), ref) for error, _, ref, _ in cases if ref is not None]
        mae_paired = mean(error for error, _ in pairs) if pairs else None
        mae_baseline = mean(ref for _, ref in pairs) if pairs else None
        results.append(dict(serie=name, atraso_dias=delay, horizonte=horizon,
                            antecedencia_dias=lead, n=len(cases),
                            mae=mean(abs(error) for error, _, _, _ in cases),
                            vies=mean(error for error, _, _, _ in cases), n_faixas=len(checks),
                            cobertura=coverage, largura_media=mean(widths) if widths else None,
                            intervalo_nominal=nominal or None, janela_calibracao_dias=window or None,
                            estado_faixa=state,
                            n_pareado=len(pairs), mae_ridge_pareado=mae_paired,
                            mae_referencia_semanal=mae_baseline,
                            reducao_mae=(1-mae_paired/mae_baseline) if mae_baseline else None))
    return dict(observado_ate=observed_until.isoformat(), resultados=results,
                criterio_faixas=dict(n_minimo=MIN_INTERVAL_CASES, tolerancia=COVERAGE_TOLERANCE),
                excluidos=dict(skipped))


def revisions(old, recent):
    shared = old.keys() & recent.keys()
    changes = [recent[key]-old[key] for key in shared if not math.isclose(recent[key], old[key], rel_tol=0, abs_tol=1e-6)]
    return dict(pares_comuns=len(shared), revisados=len(changes),
                novos=len(recent.keys()-old.keys()), removidos=len(old.keys()-recent.keys()),
                revisao_absoluta_media=mean(map(abs, changes)) if changes else None)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    actions = cli.add_subparsers(dest="action", required=True)
    action = actions.add_parser("coletar")
    action.add_argument("--anos", nargs="+", required=True, type=int)
    action.add_argument("--diretorio", type=Path, required=True)
    action.add_argument("--atraso", type=int, choices=(0, 1), default=1)
    action.add_argument("--janela-calibracao", type=int, choices=(90, 180), default=90)
    action = actions.add_parser("avaliar")
    action.add_argument("--diretorio", type=Path, required=True)
    action.add_argument("--observado", type=Path, required=True)
    action.add_argument("--observado-ate", type=date.fromisoformat, required=True)
    action = actions.add_parser("revisoes")
    action.add_argument("anterior", type=Path)
    action.add_argument("recente", type=Path)
    args = cli.parse_args()
    if args.action == "coletar":
        bundle = collect(args.anos, args.diretorio, args.atraso, args.janela_calibracao)
        output = dict(versao=bundle["sha256"], importado_em=bundle["importado_em"])
    elif args.action == "avaliar":
        from snapshots import load_snapshot
        sources = sorted((args.diretorio / "versoes").glob("*.json"))
        if not sources:
            cli.error("Nenhum manifesto arquivado")
        output = score((load_snapshot(path) for path in sources),
                       read(args.observado.read_bytes()), args.observado_ate)
    else:
        output = revisions(read(args.anterior.read_bytes()), read(args.recente.read_bytes()))
    print(json.dumps(output, ensure_ascii=False, indent=2))
