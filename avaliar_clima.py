"""Compara Ridge com e sem previsão meteorológica disponível por horizonte."""
import argparse
from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from clima import CAPITALS, daily_forecasts, download, request_url, temperature_available
from modelos import DAY, fit_ridge, metrics, sample, validation_dates
from series import read

TEST_START, TEST_END = date(2026, 12, 1), date(2026, 12, 25)
DELAY = 1


def batch(load, weather, start, end):
    x, y, _ = sample(load, start, end, DELAY)
    starts = [start+i*DAY for i in range((end-start).days-5)]
    if len(y) != 7*len(starts):
        raise ValueError("O experimento meteorológico exige dados completos de carga")
    augmented, indices = [], []
    for i, origin in enumerate(starts):
        try:
            temps = [temperature_available(origin+j*DAY, origin, weather) for j in range(7)]
        except KeyError:
            continue
        for j, temperature in enumerate(temps):
            pos = i*7+j
            indices.append(pos)
            augmented.append([*x[pos], temperature, max(0, temperature-24)])
    if not indices:
        raise ValueError("Janela sem origens completas de clima")
    return x[indices], np.asarray(augmented), y[indices], len(starts)-len(indices)//7


def compare(load, weather):
    begin = date(2024, 1, 1)
    start, end = validation_dates(DELAY)
    x, extra, y, train_missing = batch(load, weather, begin, start-(DELAY+1)*DAY)
    vx, ve, vy, val_missing = batch(load, weather, start, end)
    val = [metrics(vy, fit_ridge(train, y).predict(test))
           for train, test in ((x,vx),(extra,ve))]
    tx, te, ty, _ = batch(load, weather, begin, TEST_START-(DELAY+1)*DAY)
    hx, he, hy, test_missing = batch(load, weather, TEST_START, TEST_END)
    test = [metrics(hy, fit_ridge(train,ty).predict(evaluation))
            for train,evaluation in ((tx,hx),(te,he))]
    methods = ("ridge","ridge_clima")
    return dict(escolhido_2025=methods[min(range(2),key=lambda i:val[i]["mae"])],
                origens_validacao=len(vy)//7, origens_teste=len(hy)//7,
                descartadas=dict(treino=train_missing, validacao=val_missing, teste=test_missing),
                validacao=dict(zip(methods,val)), teste=dict(zip(methods,test)))


def evaluate(raw, cache):
    groups = defaultdict(dict)
    for (group,day),value in read(raw).items():
        groups[group][day]=value
    cache.mkdir(parents=True, exist_ok=True)
    result, provenance = {}, []
    for group, coordinates in CAPITALS.items():
        weather = {}
        for year in (2024,2025,2026):
            path = cache/f"{group}-{year}.json"
            start, end = date(year,1,1), min(date(year,12,31),TEST_END)
            url = request_url(coordinates,start,end)
            if not path.exists():
                payload = download(url)
                daily_forecasts(payload)
                path.write_bytes(payload)
            payload = path.read_bytes()
            weather.update(daily_forecasts(payload))
            provenance.append(dict(serie=group, ano=year, url=url, sha256=sha256(payload).hexdigest()))
        result[group] = compare(groups[group],weather)
    return dict(sha256_carga=sha256(raw).hexdigest(), fontes=provenance, series=result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("csv", type=Path)
    cli.add_argument("--cache", type=Path, required=True)
    args = cli.parse_args()
    print(json.dumps(evaluate(args.csv.read_bytes(),args.cache), indent=2))
