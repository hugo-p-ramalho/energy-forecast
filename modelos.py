"""Comparação temporal de modelos diretos por subsistema."""
import argparse
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from forecast import METHODS, predict
from series import read

DAY = timedelta(days=1)
VALIDATION = (date(2025, 1, 1), date(2025, 12, 31))
HOLDOUT = (date(2026, 1, 1), date(2026, 11, 30))


def features(values, first, target, delay):
    known = first - (delay + 1) * DAY
    phase = 2 * np.pi * (target.timetuple().tm_yday - 1) / 365.25
    lag_day = target - timedelta(days=7)
    if lag_day > known:
        lag_day -= timedelta(days=7)
    lags = [values[lag_day - timedelta(weeks=w)] for w in range(4)]
    return [*(values[known - i * DAY] for i in (0, 1, 2, 6, 13)),
            *lags, *(float(target.weekday() == i) for i in range(7)),
            np.sin(phase), np.cos(phase), (target-first).days + 1]


def sample(values, start, end, delay):
    rows = []
    while start + 6 * DAY <= end:
        known = start - (delay+1) * DAY
        try:
            week = []
            for step in range(7):
                day = start + step * DAY
                h = (step + delay) % 7 + 1
                refs = [predict(values, known, h, name) for name in METHODS]
                week.append((features(values, start, day, delay), values[day], refs))
            rows.extend(week)
        except KeyError:
            pass
        start += DAY
    if not rows:
        raise ValueError("Janela sem origens completas")
    return tuple(np.asarray(col) for col in zip(*rows))


def fit_ridge(x, y):
    return make_pipeline(StandardScaler(), Ridge(alpha=10)).fit(x, y)


def fit_models(x, y):
    return {
        "ridge": fit_ridge(x, y),
        "hist_gradient_boosting": HistGradientBoostingRegressor(
            max_iter=100, max_leaf_nodes=15, random_state=42, early_stopping=False).fit(x,y),
    }


def metrics(actual, estimate):
    diff = (estimate-actual).reshape(-1,7)
    abs_err = abs(diff)
    return dict(mae=float(abs_err.mean()), rmse=float(np.sqrt(np.mean(diff**2))),
                mae_horizonte=abs_err.mean(axis=0).tolist())


def score(batch, models):
    x,y,refs = batch
    return {**{name: metrics(y, refs[:,i]) for i,name in enumerate(METHODS)},
            **{name: metrics(y, model.predict(x)) for name,model in models.items()}}


def validation_dates(delay):
    return VALIDATION[0], min(VALIDATION[1], HOLDOUT[0]-(delay+1)*DAY)


def experiment(values, delay):
    begin = min(values)
    train = sample(values, begin, VALIDATION[0]-(delay+1)*DAY, delay)
    validation_window = validation_dates(delay)
    validation = sample(values, *validation_window, delay)
    val_scores = score(validation, fit_models(*train[:2]))
    chosen = min(val_scores, key=lambda key: val_scores[key]["mae"])
    baseline = min(METHODS, key=lambda key: val_scores[key]["mae"])
    full = sample(values, begin, HOLDOUT[0]-(delay+1)*DAY, delay)
    final = sample(values, *HOLDOUT, delay)
    final_scores = score(final, fit_models(*full[:2]))
    gain = 1 - final_scores[chosen]["mae"] / final_scores[baseline]["mae"]
    return dict(escolhido_2025=chosen, referencia_2025=baseline,
                origens_validacao=len(validation[1])//7, origens_teste=len(final[1])//7,
                fim_validacao=validation_window[1].isoformat(),
                origens_validacao_descartadas=(validation_window[1]-validation_window[0]).days-5-len(validation[1])//7,
                origens_teste_descartadas=(HOLDOUT[1]-HOLDOUT[0]).days-5-len(final[1])//7,
                validacao=val_scores, teste=final_scores, ganho_mae_relativo=gain)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("csv", type=Path)
    args = cli.parse_args()
    raw = args.csv.read_bytes()
    groups = defaultdict(dict)
    for (key, day), value in read(raw).items():
        groups[key][day] = value
    result = {str(delay): {key: experiment(values, delay) for key, values in groups.items()}
              for delay in (0,1)}
    print(json.dumps(dict(sha256=sha256(raw).hexdigest(), cenarios=result), indent=2))
