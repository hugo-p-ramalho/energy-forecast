"""Bandas empíricas por horizonte para previsões Ridge."""
import argparse
from collections import defaultdict
from datetime import timedelta
import json
from pathlib import Path

import numpy as np

from modelos import DAY, HOLDOUT, VALIDATION, fit_ridge, sample, validation_dates
from series import read


FIXED_HOLIDAYS = {(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2),
                  (11, 15), (11, 20), (12, 25)}


def residual_bands(errors):
    return np.quantile(errors.reshape(-1, 7), [.05, .95], axis=0).T


def audit(values, delay):
    start = min(values)
    train = sample(values, start, VALIDATION[0]-(delay+1)*DAY, delay)
    x, y, _ = sample(values, *validation_dates(delay), delay)
    bands = residual_bands(y-fit_ridge(*train[:2]).predict(x))
    train_final = sample(values, start, HOLDOUT[0]-(delay+1)*DAY, delay)
    x, y, _ = sample(values, *HOLDOUT, delay)
    errors = (y-fit_ridge(*train_final[:2]).predict(x)).reshape(-1, 7)
    covered = (errors >= bands[:, 0]) & (errors <= bands[:, 1])
    # One target date per origin for each horizon.
    starts = [HOLDOUT[0]+i*DAY for i in range((HOLDOUT[1]-HOLDOUT[0]).days-5)]
    if len(starts) != len(errors):
        raise ValueError("A auditoria de calendário requer cobertura completa no teste")
    targets = [[day+timedelta(days=h) for h in range(7)] for day in starts]
    weekends = np.array([[d.weekday() >= 5 for d in row] for row in targets])
    holidays = np.array([[(d.month,d.day) in FIXED_HOLIDAYS for d in row] for row in targets])
    peak_threshold = float(np.quantile(train_final[1], .95))
    peaks = y.reshape(-1, 7) >= peak_threshold

    def subset(mask):
        selected = errors[mask]
        return dict(n=len(selected), mae=float(abs(selected).mean()) if len(selected) else None,
                    vies=float(-selected.mean()) if len(selected) else None)

    return dict(origens=len(errors), cobertura=float(covered.mean()),
                cobertura_horizonte=covered.mean(axis=0).tolist(),
                largura_horizonte=(bands[:, 1]-bands[:, 0]).tolist(),
                vies_por_horizonte=(-errors.mean(axis=0)).tolist(),
                cortes={"fim_de_semana": subset(weekends), "dias_sem_fim_de_semana_ou_feriado_fixo": subset(~(weekends | holidays)),
                        "feriados_nacionais_fixos": subset(holidays),
                        "carga_acima_p95_treino": subset(peaks)})


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("csv", type=Path)
    args = cli.parse_args()
    groups = defaultdict(dict)
    for (name, day), value in read(args.csv.read_bytes()).items():
        groups[name][day] = value
    print(json.dumps({delay: {name: audit(values, delay) for name, values in groups.items()}
                      for delay in (0, 1)}, indent=2))
