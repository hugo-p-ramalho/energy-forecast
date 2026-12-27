"""API que serve previsões pré-calculadas na inicialização."""
from datetime import date, datetime, timedelta, timezone
from hmac import compare_digest
import os
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles

from pydantic import BaseModel, Field

from servico import forecasts
from snapshots import load_snapshot

KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)
ROOT = Path(__file__).resolve().parent


class BatchRequest(BaseModel):
    series: Annotated[list[str], Field(min_length=1, max_length=30)]


class Point(BaseModel):
    data: date
    valor: float


class Prediction(Point):
    inferior: float | None = None
    superior: float | None = None


class ForecastResponse(BaseModel):
    serie: str
    modelo: str
    versao_dados: str
    ultimo_observado: date
    atraso_dias: int
    observado: list[Point]
    previsao: list[Prediction]
    gerado_em: datetime
    intervalo_nominal: float | None = None
    unidade: str
    idade_dados_dias: int
    desatualizada: bool
    atualizacao_ok: bool
    importado_em: datetime


class BatchResponse(BaseModel):
    previsoes: list[ForecastResponse]


def create_app(path=None, delay=None, key=None):
    artifact = os.getenv("ENERGY_SNAPSHOT") if path is None else None
    delay = int(os.getenv("ENERGY_DELAY", "0")) if delay is None else delay
    secret = (os.getenv("ENERGY_API_KEY", "") if key is None else key).encode()
    if os.getenv("ENERGY_REQUIRE_KEY") == "1" and not secret:
        raise ValueError("ENERGY_API_KEY é obrigatória")
    if artifact:
        artifact = Path(artifact)
        seen = artifact.stat().st_mtime_ns
        bundle = load_snapshot(artifact)
    else:
        source = Path(path or os.environ["ENERGY_CSV"])
        bundle = {"series": forecasts(source.read_bytes(), delay),
                  "importado_em": datetime.now(timezone.utc).isoformat()}
        seen = None
    lock = Lock()
    max_age = int(os.getenv("ENERGY_MAX_AGE_DAYS", "2"))
    if max_age < 0:
        raise ValueError("ENERGY_MAX_AGE_DAYS deve ser não negativo")

    def current():
        nonlocal seen, bundle
        if not artifact:
            return bundle, True
        with lock:
            try:
                stamp = artifact.stat().st_mtime_ns
                if stamp != seen:
                    candidate = load_snapshot(artifact)
                    for name, row in bundle["series"].items():
                        if (name not in candidate["series"] or
                                candidate["series"][name]["ultimo_observado"] < row["ultimo_observado"]):
                            raise ValueError("Snapshot incompleto ou anterior")
                    bundle = candidate
                    seen = stamp
                return bundle, True
            except (OSError, KeyError, TypeError, ValueError):
                return bundle, False

    def serialize(row, active, update_ok):
        today = datetime.now(timezone(timedelta(hours=-3))).date()
        age = (today - date.fromisoformat(row["ultimo_observado"])).days
        return {**row, "unidade": unit, "idade_dados_dias": age,
                "desatualizada": (age < 0 or age > max_age or
                                  date.fromisoformat(row["previsao"][0]["data"]) < today or not update_ok),
                "atualizacao_ok": update_ok, "importado_em": active["importado_em"]}
    unit = os.getenv("ENERGY_UNIT", "unidade da série")
    app = FastAPI(title="Energy Forecast", version="1.0.0")

    def authorize(key: str | None = Security(KEY_HEADER)):
        if secret and not compare_digest((key or "").encode(), secret):
            raise HTTPException(401, "Chave ausente ou inválida")

    @app.get("/health")
    def health():
        return {"status": "ok" if current()[1] else "degradado"}

    @app.get("/v1/series", dependencies=[Depends(authorize)])
    def list_series():
        return {"series": sorted(current()[0]["series"]), "unidade": unit}

    @app.get("/v1/previsoes/{serie}", response_model=ForecastResponse,
             response_model_exclude_none=True, dependencies=[Depends(authorize)])
    def forecast(serie: str):
        active, update_ok = current()
        snapshots = active["series"]
        if serie not in snapshots:
            raise HTTPException(404, "Série inexistente")
        return serialize(snapshots[serie], active, update_ok)

    @app.post("/v1/previsoes/lote", response_model=BatchResponse,
              response_model_exclude_none=True, dependencies=[Depends(authorize)])
    def batch(body: BatchRequest):
        active, update_ok = current()
        snapshots = active["series"]
        if any(name not in snapshots for name in body.series):
            raise HTTPException(404, "Uma ou mais séries inexistentes")
        return {"previsoes": [serialize(snapshots[name], active, update_ok)
                              for name in body.series]}

    app.mount("/painel", StaticFiles(directory=ROOT / "web", html=True), name="painel")
    return app
