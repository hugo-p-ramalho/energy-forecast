"""API que serve previsões pré-calculadas na inicialização."""
from hmac import compare_digest
import os
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles

from servico import forecasts

KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)
ROOT = Path(__file__).resolve().parent


def create_app(path=None, delay=None, key=None):
    path = Path(path or os.environ["ENERGY_CSV"])
    delay = int(os.getenv("ENERGY_DELAY", "0")) if delay is None else delay
    secret = (os.getenv("ENERGY_API_KEY", "") if key is None else key).encode()
    if os.getenv("ENERGY_REQUIRE_KEY") == "1" and not secret:
        raise ValueError("ENERGY_API_KEY é obrigatória")
    snapshots = forecasts(path.read_bytes(), delay)
    unit = os.getenv("ENERGY_UNIT", "unidade da série")
    app = FastAPI(title="Energy Forecast", version="1.0.0")

    def authorize(key: str | None = Security(KEY_HEADER)):
        if secret and not compare_digest((key or "").encode(), secret):
            raise HTTPException(401, "Chave ausente ou inválida")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/v1/series", dependencies=[Depends(authorize)])
    def list_series():
        return {"series": sorted(snapshots), "unidade": unit}

    @app.get("/v1/previsoes/{serie}", dependencies=[Depends(authorize)])
    def forecast(serie: str):
        if serie not in snapshots:
            raise HTTPException(404, "Série inexistente")
        return {**snapshots[serie], "unidade": unit}

    app.mount("/painel", StaticFiles(directory=ROOT / "web", html=True), name="painel")
    return app
