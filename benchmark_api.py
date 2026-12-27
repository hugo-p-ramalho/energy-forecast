"""Mede latência local do lote em regime estável."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from statistics import median
from time import perf_counter

from cliente import consultar_lote


def benchmark(url, series, count=120, workers=4):
    key = os.getenv("ENERGY_API_KEY")

    def request(_):
        start = perf_counter()
        result = consultar_lote(url, series, chave=key)
        elapsed = (perf_counter()-start)*1000
        if [item["serie"] for item in result["previsoes"]] != series:
            raise ValueError("Resposta divergente")
        return elapsed

    request(0)
    with ThreadPoolExecutor(workers) as pool:
        samples = sorted(pool.map(request, range(count)))
    return dict(requisicoes=count, clientes=workers, series_por_lote=len(series),
                mediana_ms=round(median(samples), 3),
                p95_ms=round(samples[math.ceil(.95*count)-1], 3))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("series", nargs="+")
    cli.add_argument("--url", default="http://127.0.0.1:8000")
    args = cli.parse_args()
    print(json.dumps(benchmark(args.url, args.series), indent=2))
