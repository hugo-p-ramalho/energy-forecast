"""Preserva somente previsões e relatórios operacionais em um arquivo Git."""
import argparse
import re
from pathlib import Path


def store(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as output:
            output.write(content)
    except FileExistsError:
        if path.read_bytes() != content:
            raise ValueError(f"Já existe uma versão diferente de {path.name}") from None


def archive(staged, destination, run_id):
    if not re.fullmatch(r"[0-9]+(?:-[0-9]+)?", run_id):
        raise ValueError("ID da execução inválido")
    for subdir in ("versoes", "coletas"):
        for path in sorted((staged/subdir).glob("*.json")):
            store(destination/subdir/path.name, path.read_bytes())
    for filename in ("avaliacao.json", "resumo.md"):
        store(destination/"relatorios"/run_id/filename, (staged/filename).read_bytes())
    readme = destination/"README.md"
    if not readme.exists():
        store(readme, (
            "# Histórico prospectivo do Energy Forecast\n\n"
            "Esta branch arquiva emissões, recibos de fontes públicas e relatórios. "
            "Os dados brutos ficam fora da branch. Consulte a documentação na main.\n"
        ).encode())


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("artefato", type=Path)
    cli.add_argument("destino", type=Path)
    cli.add_argument("execucao")
    args = cli.parse_args()
    archive(args.artefato, args.destino, args.execucao)
