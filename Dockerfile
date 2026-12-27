FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements*.txt ./
RUN --mount=type=secret,id=ca_bundle if [ -f /run/secrets/ca_bundle ]; then export PIP_CERT=/run/secrets/ca_bundle; fi; python -m pip install --no-cache-dir --only-binary=:all: -r requirements-api.txt
COPY --chown=10001:10001 api.py forecast.py intervalos.py modelos.py series.py servico.py snapshots.py ./
COPY --chown=10001:10001 web web
COPY --chown=10001:10001 exemplos exemplos
ENV ENERGY_CSV=/app/exemplos/estoque.csv
USER 10001:10001
EXPOSE 8000
CMD ["python","-m","uvicorn","api:create_app","--factory","--host","0.0.0.0","--port","8000"]
