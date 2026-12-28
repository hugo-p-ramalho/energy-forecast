"""Prepara previsões de sete dias sobre um snapshot diário."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from forecast import predict
from intervalos import residual_bands
from modelos import DAY, features, fit_ridge, sample
from series import read


def forecasts(raw, delay=0, *, calibration_days=90):
    if delay not in (0, 1):
        raise ValueError("Atraso suportado: zero ou um dia")
    if calibration_days < 36:
        raise ValueError("A janela de calibração exige ao menos 36 dias")
    version = sha256(raw).hexdigest()
    groups = defaultdict(dict)
    for (name, day), value in read(raw).items():
        groups[name][day] = value
    result = {}
    generated = datetime.now(timezone.utc).isoformat()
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
        bounds = None
        calibration_start = known - (calibration_days - 1) * DAY
        if (known-min(values)).days >= calibration_days + 90:
            try:
                train = sample(values, min(values), calibration_start-(delay+1)*DAY, delay)
                cx, cy, _ = sample(values, calibration_start, known, delay)
                if len(cy) >= 30 * 7:
                    bounds = residual_bands(cy-fit_ridge(*train[:2]).predict(cx))
            except ValueError:
                bounds = None
        prediction = []
        for i, (day, value) in enumerate(zip(days, estimates)):
            seasonal_horizon = (i + delay) % 7 + 1
            weekly = predict(values, known, seasonal_horizon, "semana_anterior")
            row = {"data": day.isoformat(), "valor": float(value),
                   "referencia_semanal": weekly}
            if bounds is not None:
                row.update(inferior=float(value+bounds[i, 0]),
                           superior=float(value+bounds[i, 1]))
            prediction.append(row)
        result[name] = {
            "serie": name, "modelo": "ridge-v1", "versao_dados": version,
            "ultimo_observado": known.isoformat(), "atraso_dias": delay,
            "observado": [{"data": day.isoformat(), "valor": values[day]}
                          for day in sorted(values)[-14:]],
            "gerado_em": generated, "intervalo_nominal": .90 if bounds is not None else None,
            "janela_calibracao_dias": calibration_days if bounds is not None else None,
            "previsao": prediction,
        }
    return result
