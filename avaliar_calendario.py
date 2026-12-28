"""Avalia sinais de calendário aferíveis antes da previsão."""
import argparse
from collections import defaultdict
from datetime import date, timedelta
import json
from pathlib import Path

import numpy as np

from intervalos import FIXED_HOLIDAYS
from modelos import DAY, fit_ridge, metrics, sample, validation_dates
from series import read

TEST_START = date(2026, 12, 1)
TEST_END = date(2026, 12, 25)
DELAY = 1


def easter(year):
    a, b = year % 19, year // 100
    c = year % 100
    h = (19*a + b - b//4 - (b-(b+8)//25+1)//3 + 15) % 30
    l = (32 + 2*(b%4) + 2*(c//4) - h - c%4) % 7
    month, day = divmod(h + l - 7*((a+11*h+22*l)//451) + 114, 31)
    return date(year, month, day+1)


def flags(day):
    return (float((day.month, day.day) in FIXED_HOLIDAYS),
            float((day-easter(day.year)).days in (-48, -47, -2, 60)))


def batch(series, start, end):
    x, y, _ = sample(series, start, end, DELAY)
    days = [start + timedelta(days=origin+h)
            for origin in range((end-start).days-5) for h in range(7)]
    if len(days) != len(y):
        raise ValueError("Calendário requer origens completas")
    return x, np.column_stack((x, [flags(day) for day in days])), y


def compare(series):
    begin = min(series) + 45*DAY
    start, end = validation_dates(DELAY)
    x, extra, y = batch(series, begin, start-(DELAY+1)*DAY)
    vx, ve, vy = batch(series, start, end)
    validation = [metrics(vy, fit_ridge(train, y).predict(val))
                  for train, val in ((x, vx), (extra, ve))]
    choice = min(range(2), key=lambda i: validation[i]["mae"])
    tx, te, ty = batch(series, begin, TEST_START-(DELAY+1)*DAY)
    hx, he, hy = batch(series, TEST_START, TEST_END)
    test = [metrics(hy, fit_ridge(train, ty).predict(holdout))
            for train, holdout in ((tx, hx), (te, he))]
    return dict(origens_teste=len(hy)//7, escolhido_2025=("ridge","ridge_calendario")[choice],
                validacao=dict(zip(("ridge","ridge_calendario"),validation)),
                teste=dict(zip(("ridge","ridge_calendario"),test)))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("csv", type=Path)
    groups = defaultdict(dict)
    for (name, day), value in read(cli.parse_args().csv.read_bytes()).items():
        groups[name][day] = value
    print(json.dumps({name: compare(series) for name, series in groups.items()}, indent=2))
