"""Prepara previsões de sete dias sobre um snapshot diário."""
from collections import defaultdict
from datetime import timedelta
from hashlib import sha256

from modelos import DAY, features, fit_ridge, sample
from series import read


def forecasts(raw, delay=0):
    if delay not in (0, 1):
        raise ValueError("Atraso suportado: zero ou um dia")
    version = sha256(raw).hexdigest()
    groups = defaultdict(dict)
    for (name, day), value in read(raw).items():
        groups[name][day] = value
    result = {}
    for name, values in groups.items():
        known = max(values)
        first = known + (delay + 1) * DAY
        x, y, _ = sample(values, min(values), known, delay)
        try:
            days = [first + timedelta(days=i) for i in range(7)]
            future = [features(values, first, day, delay) for day in days]
        except KeyError as exc:
            raise ValueError(f"Histórico recente insuficiente para {name}") from exc
        estimates = fit_ridge(x, y).predict(future)
        result[name] = {
            "serie": name, "modelo": "ridge-v1", "versao_dados": version,
            "ultimo_observado": known.isoformat(), "atraso_dias": delay,
            "observado": [{"data": day.isoformat(), "valor": values[day]}
                          for day in sorted(values)[-14:]],
            "previsao": [{"data": day.isoformat(), "valor": float(value)}
                         for day, value in zip(days, estimates)],
        }
    return result
