"""Cliente de exemplo sem dependências externas."""
import argparse
import json
import os
from urllib.parse import quote
from urllib.request import Request, urlopen


def consultar(base, serie, chave=None, timeout=10):
    request = Request(base.rstrip("/") + "/v1/previsoes/" + quote(serie, safe=""))
    if chave:
        request.add_unredirected_header("X-API-Key", chave)
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


def consultar_lote(base, series, chave=None, timeout=10):
    headers = {"Content-Type": "application/json"}
    request = Request(base.rstrip("/") + "/v1/previsoes/lote", headers=headers,
                      data=json.dumps({"series": list(series)}).encode())
    if chave:
        request.add_unredirected_header("X-API-Key", chave)
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("serie")
    cli.add_argument("--url", default="http://127.0.0.1:8000")
    args = cli.parse_args()
    print(json.dumps(consultar(args.url, args.serie, os.getenv("ENERGY_API_KEY")), indent=2))
