# Energy Forecast

Previsão de carga média diária em MW médios para os quatro subsistemas do Sistema Interligado Nacional. A primeira entrega cobre ingestão de dados públicos e avaliação das referências de previsão.

## Fonte e reprodução

Use os CSVs 2022 a 2025 da série diária [Carga de Energia do ONS](https://dados.ons.org.br/dataset/carga-energia-diaria). O padrão de endereço dos arquivos é:

```sh
for ano in 2022 2023 2024 2025; do
  curl --fail --location "https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/carga_energia_di/CARGA_ENERGIA_${ano}.csv" -o "energy${ano}.csv"
done
python series.py --fonte ons --saida serie-ons.csv energy2022.csv energy2023.csv energy2024.csv energy2025.csv
python forecast.py serie-ons.csv
python forecast.py serie-ons.csv --atraso 1
python -m unittest
```

São 5.844 registros, 1.461 por subsistema, de 2022-01-01 a 2025-12-31 sem lacunas internas. cobertura.json registra a cobertura e o SHA-256 de cada arquivo. Os dados de origem ficam fora do pacote.

## Avaliação de 2025

A cada origem diária, projetamos os sete dias seguintes. A avaliação usa 359 origens completas por subsistema e calcula erro absoluto por horizonte, MAE e RMSE. Os alvos se repetem entre janelas. Os 2.513 erros por subsistema são pares de data e horizonte, com dependência entre si.

| Subsistema | Persistência | Semana anterior | Média de quatro semanas |
|---|---:|---:|---:|
| Norte | 318,8 | 208,4 | 199,6 |
| Nordeste | 692,0 | 424,5 | 390,9 |
| Sul | 1.537,8 | 874,5 | 887,9 |
| Sudeste/Centro-Oeste | 3.140,9 | 2.119,1 | 1.899,7 |

Valores em MAE de MW médios. A média usa o mesmo dia da semana nas quatro ocorrências anteriores disponíveis. O cenário de atraso simula um dia sem observar a carga mais recente. O ONS pode revisar os dados. Os CSVs atuais não reconstituem o que estava publicado em cada data histórica, então estas métricas são retrospectivas. 2025 já foi examinado e não serve como teste inédito na próxima comparação.

## Reutilização

O contrato é CSV UTF-8 com serie, data no formato AAAA-MM-DD e valor numérico finito. Use `python series.py --saida normalizada.csv exemplo.csv` para produzir um CSV normalizado e um relatório de cobertura. O adaptador recusa duplicatas, registra lacunas e não sobrescreve a saída. O avaliador descarta origens com observações necessárias ausentes e reporta a contagem. Use forecast.predict em Python para integrar as referências sem serviço externo. Não há dependências além da biblioteca padrão.

## Etapas

1. Ingestão, cobertura e documentação da fonte.
2. Referências e avaliação retrospectiva por horizonte.
3. Comparação com modelos treinados e avaliação temporal com data de corte reservada.
4. Integração, demonstração e validação final.
