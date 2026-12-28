"""Validação, arquivamento e ativação atômica de versões."""
import argparse
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat, model_validator

from servico import forecasts


class Point(BaseModel):
    data: date
    valor: FiniteFloat


class Prediction(Point):
    referencia_semanal: FiniteFloat | None = None
    inferior: FiniteFloat | None = None
    superior: FiniteFloat | None = None


class SeriesSnapshot(BaseModel):
    serie: str
    modelo: str
    versao_dados: str
    ultimo_observado: date
    atraso_dias: Literal[0, 1]
    observado: Annotated[list[Point], Field(min_length=1, max_length=14)]
    previsao: Annotated[list[Prediction], Field(min_length=7, max_length=7)]
    gerado_em: AwareDatetime
    intervalo_nominal: Annotated[FiniteFloat, Field(gt=0, lt=1)] | None = None
    janela_calibracao_dias: Annotated[int, Field(ge=36)] | None = None

    @model_validator(mode="after")
    def validate_dates_and_bounds(self):
        observed = [point.data for point in self.observado]
        if observed != sorted(set(observed)) or observed[-1] != self.ultimo_observado:
            raise ValueError("Histórico desordenado ou incompatível com o corte")
        for step, point in enumerate(self.previsao, self.atraso_dias + 1):
            if point.data != self.ultimo_observado + timedelta(days=step):
                raise ValueError("Datas de previsão incompatíveis com o corte")
            if self.intervalo_nominal is None:
                if point.inferior is not None or point.superior is not None:
                    raise ValueError("Limites sem intervalo nominal")
            elif point.inferior is None or point.superior is None or point.inferior > point.superior:
                raise ValueError("Limites de previsão inválidos")
        return self


class Snapshot(BaseModel):
    schema_version: Literal[1] = Field(alias="schema")
    importado_em: AwareDatetime
    sha256: str
    series: Annotated[dict[str, SeriesSnapshot], Field(min_length=1)]

    @model_validator(mode="after")
    def validate_series(self):
        for name, row in self.series.items():
            if name != row.serie or row.versao_dados != self.sha256:
                raise ValueError("Identificador ou versão da série incompatível")
        return self


def load_snapshot(path):
    return Snapshot.model_validate_json(path.read_bytes()).model_dump(mode="json", by_alias=True)


def activate(csv, directory, delay, group_read=False, *, calibration_days=90):
    directory.mkdir(parents=True, exist_ok=True)
    raw = csv.read_bytes()
    digest = sha256(raw).hexdigest()
    current = directory / "ativo.json"
    previous = load_snapshot(current) if current.exists() else None
    series = forecasts(raw, delay, calibration_days=calibration_days)
    if previous:
        for name, row in previous["series"].items():
            if name not in series or series[name]["ultimo_observado"] < row["ultimo_observado"]:
                raise ValueError(f"Atualização remove ou retrocede a série {name}")
    bundle = dict(schema=1, importado_em=datetime.now(timezone.utc).isoformat(),
                  sha256=digest, series=series)
    Snapshot.model_validate(bundle)
    history = directory / "originais"
    history.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as source:
        source.write(raw)
    staged_source = Path(source.name)
    staged_source.replace(history / f"{digest}.csv")
    manifests = directory / "versoes"
    manifests.mkdir(exist_ok=True)
    timestamp = datetime.fromisoformat(bundle["importado_em"]).strftime("%Y%m%dT%H%M%S%fZ")
    serialized = json.dumps(bundle, allow_nan=False)
    (manifests / f"{timestamp}-{digest}.json").write_text(serialized, encoding="utf-8")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                     delete=False) as target:
        target.write(serialized)
    staged = Path(target.name)
    if group_read:
        staged.chmod(0o640)
    staged.replace(current)
    return bundle


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("csv", type=Path)
    cli.add_argument("--diretorio", type=Path, required=True)
    cli.add_argument("--atraso", type=int, choices=(0, 1), default=0)
    cli.add_argument("--leitura-grupo", action="store_true")
    cli.add_argument("--janela-calibracao", type=int, choices=(90, 180), default=90)
    args = cli.parse_args()
    result = activate(args.csv, args.diretorio, args.atraso, args.leitura_grupo,
                      calibration_days=args.janela_calibracao)
    print(result["sha256"], result["importado_em"])
