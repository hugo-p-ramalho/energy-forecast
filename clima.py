"""Coleta previsões meteorológicas históricas com antecedência preservada."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
import math
from statistics import mean
from urllib.parse import urlencode
from urllib.request import urlopen

URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
MODEL = "gfs_seamless"
LEADS = tuple(f"temperature_2m_previous_day{day}" for day in range(1, 8))
CAPITALS = {"N": (-3.12, -60.02), "NE": (-8.05, -34.88),
            "S": (-30.03, -51.23), "SE": (-23.55, -46.63)}
BRT = timezone(timedelta(hours=-3))


def request_url(coordinates, start, end):
    lat, lon = coordinates
    query = dict(latitude=lat, longitude=lon, hourly=",".join(LEADS),
                 models=MODEL, start_date=start.isoformat(), end_date=end.isoformat(),
                 timezone="America/Sao_Paulo")
    return URL + "?" + urlencode(query)


def daily_forecasts(raw):
    data = json.loads(raw)
    if data.get("utc_offset_seconds") != -10800:
        raise ValueError("Resposta meteorológica fora do UTC−3 esperado")
    hourly = data["hourly"]
    timestamps = [datetime.fromisoformat(value).replace(tzinfo=BRT)
                  for value in hourly["time"]]
    if timestamps != sorted(set(timestamps)):
        raise ValueError("Horas meteorológicas fora de ordem ou duplicadas")
    daily = defaultdict(dict)
    for h, key in enumerate(LEADS, 1):
        values = hourly[key]
        if len(values) != len(timestamps):
            raise ValueError("Quantidade de previsões incompatível com a de horas")
        for stamp, value in zip(timestamps, values):
            if value is not None and math.isfinite(value):
                daily[stamp.date(), h][stamp.hour] = value
    return {key: mean(hours.values()) for key, hours in daily.items()
            if set(hours) == set(range(24))}


def temperature_available(day, first, weather):
    h = (day-first).days+1
    if not 1 <= h <= 7:
        raise ValueError("Horizonte climático fora de 1 a 7 dias")
    # Shift each valid hour back h days: latest nominal issue is D-1 at 23:00 BRT.
    return weather[day, h]


def download(url):
    with urlopen(url, timeout=35) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Resposta meteorológica excede o tamanho esperado")
    return raw
