"""Auditoria amostral do mesmo cálculo de intervalos usado no serviço."""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path
from statistics import mean

from series import read
from servico import forecasts

ORIGINS = [date(2026, month, 1) for month in (1, 4, 7, 10)]


def interval_score(lower, upper, observed, nominal):
    """Escore de Winkler em MW médios para um intervalo central."""
    if lower > upper or not 0 < nominal < 1:
        raise ValueError("Faixa ou cobertura nominal inválida")
    miss = max(lower - observed, observed - upper, 0)
    return upper - lower + 2 * miss / (1 - nominal)


def audit(records, calibration_days=90):
    names = sorted({name for name, _ in records})
    if not names:
        raise ValueError("Nenhuma série para auditar")
    # Confira toda a grade antes dos ajustes. Sem o corte exato, forecasts()
    # recuaria para o último registro disponível e mudaria os dias avaliados.
    for first in ORIGINS:
        for name in names:
            for offset in range(-2, 7):
                day = first + timedelta(days=offset)
                if (name, day) not in records:
                    raise ValueError(f"Auditoria incompleta: falta {name} em {day}")
    reports = {}
    for delay in (0, 1):
        measurements = []
        for first in ORIGINS:
            known = first - timedelta(days=delay + 1)
            rows = ["serie,data,valor\n"]
            rows.extend(f"{name},{day},{value}\n" for (name, day), value in records.items()
                        if day <= known)
            snapshot = forecasts("".join(rows).encode(), delay, calibration_days=calibration_days)
            for name, result in snapshot.items():
                for horizon, point in enumerate(result["previsao"], 1):
                    if "inferior" not in point or "superior" not in point:
                        raise ValueError(f"Faixa ausente para {name} em {point['data']}")
                    value = records[name, date.fromisoformat(point["data"])]
                    measurements.append(dict(
                        serie=name, origem=first.isoformat(), data=point["data"],
                        horizonte=horizon,
                        winkler=interval_score(point["inferior"], point["superior"],
                                               value, result["intervalo_nominal"]),
                        coberto=point["inferior"] <= value <= point["superior"],
                        largura=point["superior"]-point["inferior"]))
        breakdown = []
        for horizon in range(1, 8):
            group = [m for m in measurements if m["horizonte"] == horizon]
            breakdown.append(dict(
                horizonte=horizon, antecedencia_dias=horizon + delay, total=len(group),
                cobertura=mean(m["coberto"] for m in group),
                largura_media=mean(m["largura"] for m in group),
                winkler_medio=mean(m["winkler"] for m in group)))
        reports[delay] = dict(total=len(measurements), por_horizonte=breakdown,
                              winkler_medio=mean(m["winkler"] for m in measurements),
                              cobertos=sum(m["coberto"] for m in measurements),
                              casos=measurements)
    return reports


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("csv", type=Path)
    cli.add_argument("--janela", type=int, default=90)
    args = cli.parse_args()
    print(json.dumps(audit(read(args.csv.read_bytes()), args.janela), indent=2))
