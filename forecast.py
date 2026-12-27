"""Previsão diária e avaliação por origem móvel."""
import argparse
from collections import defaultdict
from datetime import date, timedelta
import json
from pathlib import Path
from statistics import mean

from series import read

METHODS = ("persistencia", "semana_anterior", "media_4_semanas")


def predict(values, origin, horizon, method):
    if method not in METHODS or not 1 <= horizon <= 7:
        raise ValueError("Método inválido ou horizonte fora de 1 a 7 dias")
    if method == "persistencia":
        return values[origin]
    day = origin + timedelta(days=horizon)
    weeks = 4 if method == "media_4_semanas" else 1
    return mean(values[day - timedelta(weeks=i)] for i in range(1, weeks + 1))


def evaluate(records, start, end, delay=0):
    if delay < 0 or start + timedelta(days=6) > end:
        raise ValueError("Janela ou atraso inválido")
    groups = defaultdict(dict)
    for (group, day), value in records.items():
        groups[group][day] = value
    results = {}
    for group, values in groups.items():
        errors = {method: defaultdict(list) for method in METHODS}
        target = start
        missing = 0
        while target + timedelta(days=6) <= end:
            origin = target - timedelta(days=1)
            available = origin - timedelta(days=delay)
            if delay >= 7:
                raise ValueError("Atraso máximo de seis dias")
            try:
                actual = [values[target + timedelta(days=i)] for i in range(7)]
                predictions = {
                    method: [predict(values, available, (i + delay) % 7 + 1, method)
                             for i in range(7)] for method in METHODS
                }
            except KeyError:
                missing += 1
            else:
                for method, estimates in predictions.items():
                    for h, (y, p) in enumerate(zip(actual, estimates), 1):
                        errors[method][h].append(abs(y - p))
            target += timedelta(days=1)
        if not errors[METHODS[0]]:
            raise ValueError(f"Sem origens válidas para {group}")
        metrics = {}
        for method, by_h in errors.items():
            all_errors = [error for items in by_h.values() for error in items]
            metrics[method] = dict(mae=mean(all_errors),
                                   rmse=mean(error**2 for error in all_errors)**.5,
                                   mae_horizonte={h: mean(items) for h, items in by_h.items()})
        results[group] = dict(origens=len(errors[METHODS[0]][1]),
                              origens_descartadas=missing, metricas=metrics)
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("csv", type=Path)
    cli.add_argument("--inicio", type=date.fromisoformat, default=date(2025, 1, 1))
    cli.add_argument("--fim", type=date.fromisoformat, default=date(2025, 12, 31))
    cli.add_argument("--atraso", type=int, default=0)
    args = cli.parse_args()
    values = read(args.csv.read_bytes())
    print(json.dumps(evaluate(values, args.inicio, args.fim, args.atraso), indent=2))
