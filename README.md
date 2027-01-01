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

## Etapa 3 | Comparação de modelos

Baixe também o arquivo CARGA_ENERGIA_2026.csv pelo padrão acima, gravando-o como energy2026.csv. Normalize os cinco arquivos em serie-ons-2026.csv. O relatório cobertura-2026.json registra as impressões digitais dos arquivos usados. O snapshot de 2026 contém dados até 25 de dezembro. A janela de teste termina em novembro.

```sh
python -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python modelos.py serie-ons-2026.csv
```

Comparei persistência, semana anterior, média de quatro semanas, Ridge e HistGradientBoosting. Os modelos recebem valores anteriores à previsão, cargas de semanas comparáveis e atributos de calendário. Cada origem prevê os sete dias diretamente. O mesmo ajuste por subsistema recebe o horizonte como atributo. Para atraso de um dia, tanto as variáveis quanto o último rótulo de treino respeitam o corte de disponibilidade simulado.

Treinei até 2024, escolhi por MAE em 2025 e reajustei usando somente observações disponíveis antes da primeira origem de teste. O teste cobriu janeiro a novembro de 2026, com 328 origens completas por subsistema e cenário. Os hiperparâmetros das duas famílias foram fixados antes da comparação. A referência de cada subsistema foi selecionada em 2025.

| Subsistema | MAE referência | MAE Ridge | Queda | Queda com atraso de 1 dia |
|---|---:|---:|---:|---:|
| Norte | 238,8 | 202,2 | 15,32% | 14,52% |
| Nordeste | 423,9 | 399,4 | 5,77% | 4,74% |
| Sul | 868,4 | 751,0 | 13,51% | 13,23% |
| Sudeste/Centro-Oeste | 1.933,0 | 1.794,1 | 7,19% | 5,96% |

MAE em MW médios. Veja resultados-modelos.json para RMSE, métricas por horizonte e todos os candidatos. As origens sobrepõem datas. A comparação descreve erro observado e não mede significância, economia operacional ou desempenho sob atraso real de publicação. A etapa 4 prepara o uso em outro sistema.

## Etapa 4 | Reutilização e demonstração

Com Python 3.12 em ambiente virtual, instale as dependências e rode a API em loopback.

```sh
python -m pip install -r requirements-api.txt
ENERGY_CSV=exemplos/estoque.csv ENERGY_UNIT=unidades python -m uvicorn api:create_app --factory --host 127.0.0.1
```

Abra o painel em http://127.0.0.1:8000/painel/. O CSV de estoque é sintético e serve para testar o contrato. Para a demonstração com o ONS, informe o caminho do CSV normalizado e ENERGY_UNIT='MW médios'. A imagem abaixo usa o snapshot real com observações até 25 de dezembro de 2026.

![Painel com série observada e previsão de sete dias para o Sudeste e Centro-Oeste](docs/painel.png)

Em outro terminal, execute `python cliente.py estoque`. Outros sistemas podem importar consultar de cliente.py ou chamar GET /v1/previsoes/{serie}, com o identificador da série como segmento da URL sem barras. GET /v1/series lista os identificadores. A documentação OpenAPI fica em /docs. Use /health para verificar a inicialização.

- Configure ENERGY_CSV com UTF-8 e cabeçalhos serie,data,valor. Use ponto decimal. Cada linha deve ter o mesmo número de campos do cabeçalho. Colunas adicionais são permitidas com nomes únicos. Forneça histórico suficiente para montar ao menos uma janela de treino completa, além de dados recentes sem lacunas nas datas usadas pelos atributos. O serviço recusa iniciar quando uma série não tem o histórico requerido.
- ENERGY_DELAY aceita 0 ou 1. Com atraso 1, a primeira previsão começa dois dias depois da última observação. As respostas incluem as datas, a última observação, o modelo, a unidade e o SHA-256 do CSV.
- A API prepara as séries na inicialização, ajustando Ridge com a carga disponível no snapshot. As consultas só leem as previsões já calculadas. Para atualizar o histórico, gere outro CSV e reinicie a aplicação. Verifique datas e unidade.
- Para proteger os dados, defina ENERGY_API_KEY no servidor e no cliente e use ENERGY_REQUIRE_KEY=1 no servidor. A chave vai no cabeçalho X-API-Key. A API retorna 401 para chave ausente ou inválida e 404 para série desconhecida. Para acesso pela rede, configure HTTPS e controles de infraestrutura.
- Para executar os testes, instale httpx==0.28.1 além dos requisitos da API e rode `python -m unittest`.

O modelo foi validado nas séries e no período descritos na etapa 3. Ao trocar de domínio, refaça a seleção e a avaliação temporal. O exemplo sintético valida o contrato de integração.

## Operação e atualização segura

Use o modo snapshot para manter histórico e atualizar o serviço sem reiniciar.

```sh
python snapshots.py serie-ons-2026.csv --diretorio snapshots --atraso 1
ENERGY_SNAPSHOT=snapshots/ativo.json ENERGY_UNIT='MW médios' python -m uvicorn api:create_app --factory --host 127.0.0.1
```

O operador deve obter os CSVs oficiais e normalizá-los antes de executar a atualização. Use um único processo escritor por diretório. A ativação troca atomicamente o manifesto, rejeita séries removidas e datas retroativas e arquiva os bytes do CSV por hash e cada manifesto por horário de importação. Preserve também o relatório de cobertura de cada coleta para rastrear os arquivos da fonte. O timestamp informa quando o projeto importou a versão. A data de publicação original pelo ONS continua desconhecida.

O serviço recarrega o manifesto em consultas seguintes. Se uma atualização ficar ilegível ou remover séries, continua servindo o último snapshot válido em memória com atualizacao_ok=false e desatualizada=true. Uma inicialização nova exige um manifesto válido. Para reversão intencional, restaure uma versão arquivada e reinicie o serviço. Trate previsões desatualizadas como inadequadas para consumo automático. O limite ENERGY_MAX_AGE_DAYS tem padrão 2, com datas avaliadas no UTC−3. A previsão também fica marcada quando o primeiro horizonte já passou.

## Faixas e auditoria

A API apresenta opcionalmente uma faixa nominal de 90% por horizonte. Usa os quantis de resíduos de uma janela recente de 90 dias, com ajuste feito antes da janela. Quando não há pelo menos 30 origens completas para calibração ou histórico mínimo, omite a faixa. O gráfico mostra a banda e a tabela apresenta seus limites.

Para auditoria retrospectiva, `python intervalos.py serie-ons-2026.csv` usa 2025 até 31 de dezembro sem atraso e até 30 de dezembro com atraso de um dia para calibrar e janeiro a novembro de 2026 para medir. Esse experimento usa outra janela de calibração e não certifica a cobertura das faixas do serviço. Nas quatro séries e nos dois cenários de atraso, a cobertura observada ficou entre **85,63% e 92,12%**. O relatório traz cobertura, largura e viés por horizonte, além de MAE em feriados nacionais fixos, fins de semana e picos definidos pelo P95 de treino. Feriados móveis, estaduais e municipais ficam fora desse recorte.

## Lote, Docker e testes

POST /v1/previsoes/lote recebe até 30 identificadores. A resposta preserva a ordem solicitada e usa uma única versão dos dados. Se uma série estiver ausente, a solicitação retorna 404. O cliente Python oferece consultar_lote e o OpenAPI documenta o corpo das previsões.

```sh
curl --fail http://127.0.0.1:8000/v1/previsoes/lote \
  -H 'Content-Type: application/json' \
  -d '{"series":["N","NE","S","SE"]}'
```

Inclua X-API-Key se o serviço exigir autenticação. Em 120 chamadas locais ao endpoint, com quatro clientes concorrentes e quatro séries por chamada, a mediana foi de 5,65 ms e o P95 de 8,44 ms. Reproduza com `python benchmark_api.py N NE S SE`. A medição exclui o treinamento offline e a rede externa.

```sh
docker build -t energy-forecast .
docker run --rm --read-only -p 127.0.0.1:8000:8000 energy-forecast
```

A imagem usa o CSV sintético por padrão e usuário sem privilégios. Para usar um snapshot próprio, monte o diretório de dados somente para leitura e aponte ENERGY_SNAPSHOT para ativo.json dentro do contêiner. A imagem foi construída. O daemon Docker desta nuvem não criou a camada do contêiner por falta de espaço. Extraí as camadas da própria imagem e executei seus binários e aplicativo em isolamento de sistema de arquivos somente leitura, com UID 10001. Com o CSV real do ONS montado, confirmei saúde HTTP, 401 sem chave, 28 previsões em lote com faixa e acesso ao painel. Esse teste valida os arquivos da imagem. O GitHub Actions confirmou depois o build, a inicialização do contêiner e a consulta HTTP usando o CSV de demonstração. [Ver execução](https://github.com/hugo-p-ramalho/energy-forecast/actions/runs/52150338426).

### Revisão independente e recuperação

A revisão de Ciência de Dados, Backend e DevOps identificou correções no corte temporal, na validação de snapshots, nas credenciais do cliente e no teste de contêiner. No cenário de atraso de um dia, a seleção e a calibração de referência encerram em 30/12/2025, antes da primeira origem de 2026. Os ganhos de MAE ficaram iguais após o ajuste. O relatório registra também as origens descartadas.

O cliente Python restringe a chave ao pedido original. Para montar snapshots no Docker, mantenha o arquivo privado e dê leitura ao grupo efetivo do contêiner (GID 10001 por padrão) usando `snapshots.py --leitura-grupo`, grupo do diretório e permissões de travessia adequados. Com rootless Docker, considere o mapeamento de grupos. O modo padrão do manifesto é 0600. O modo opcional é 0640. O CI testa um manifesto sintético montado e confirma autenticação, lote e UID não privilegiado.

Se ativo.json estiver corrompido, selecione um manifesto já validado da pasta versoes. Copie para um arquivo temporário no mesmo diretório com permissões adequadas e renomeie-o sobre ativo.json. Para recuar para dados anteriores, reinicie o serviço após a troca. Uma instância em execução rejeita o retrocesso para proteger a versão que está atendendo.

A auditoria do cálculo efetivamente usado no serviço, com a janela móvel de 90 dias, pode ser reproduzida com `python auditar_servico.py serie-ons-2026.csv`. A auditoria exige as duas datas de corte e os sete dias avaliados em cada série e origem. Se faltar uma dessas observações ou uma faixa, o comando informa a série e a data e interrompe o cálculo para evitar deslocar a janela ou reduzir a amostra. Foram quatro origens retrospectivas (1º de janeiro, abril, julho e outubro de 2026) e quatro subsistemas. Sem atraso, a faixa cobriu **85 de 112** observações (75,9%). Com atraso de um dia, cobriu **90 de 112** (80,4%). Essas faixas são experimentais. A amostra é pequena e os 90% são nominais. Revise a cobertura em dados futuros antes de usar as faixas para decisões.

O comando também informa cobertura, largura média e escore de Winkler por horizonte em `por_horizonte`. Com atraso de um dia, o sétimo horizonte corresponde a oito dias desde a última observação. Para a faixa central de 90%, o escore soma à largura da faixa 20 vezes a distância da observação ao intervalo, zero quando o valor está dentro. Quanto menor o escore, melhor o equilíbrio entre faixas estreitas e erros fora dos limites. Compare em MW médios nos mesmos casos e nível nominal. Cada horizonte reúne apenas 16 casos nesta auditoria, com maior influência das séries de maior escala sobre o escore médio.

## Validação prospectiva com o ONS

```sh
python acompanhar_ons.py coletar --anos 2024 2025 2026 --diretorio local/prospectivo --atraso 1
python acompanhar_ons.py avaliar --diretorio local/prospectivo --observado serie-ons-2026.csv --observado-ate 2026-12-25
python acompanhar_ons.py revisoes serie-antiga.csv serie-recente.csv
```

A coleta registra horários UTC e URLs, arquiva os arquivos originais por hash e publica um manifesto datado com as previsões emitidas. A avaliação lê os manifestos arquivados, exclui alvos anteriores ou no mesmo dia da emissão e usa a primeira emissão por subsistema, dia e configuração de atraso. Reporta MAE, viés e cobertura por horizonte. A rotina também está configurada no workflow Coleta prospectiva ONS para 12:23 UTC. Ele preserva até 90 manifestos e os arquivos de origem das duas coletas mais recentes entre execuções. O GitHub pode atrasar a execução agendada. Para retenção completa, execute o comando no seu ambiente e preserve o diretório privado `local/prospectivo`.

A primeira coleta persistida registrou **4.364 observações** entre 1º de janeiro de 2024 e 26 de dezembro de 2026. Em relação ao CSV anterior, houve quatro dias-subsistema novos, com 4.360 pares comparáveis e nenhuma revisão acima de 0,000001 MW médio. Os 2.920 pares ausentes da coleta nova são de 2022 e 2023, anos fora da seleção. Não há ainda desfechos futuros observados suficientes para métricas prospectivas.

## Comparação de janelas e calendário

Em quatro origens retrospectivas, a janela de 180 dias cobriu 95/112 observações em cada cenário. Com 90 dias, foram 85/112 sem atraso e 90/112 com atraso de um dia. A largura média aumentou de 2.932 para 3.043 MW médios sem atraso, e de 2.972 para 3.101 com atraso. O cálculo agrupa os subsistemas e horizontes. Use `python auditar_servico.py serie-ons-2026.csv --janela 180` para reproduzir. O comando de coleta e o de ativação de snapshot aceitam `--janela-calibracao 180`. A API identifica a janela quando há faixa. O padrão continua em 90 dias e a amostra não permite prometer cobertura nominal.

O experimento `python avaliar_calendario.py serie-ons-2026.csv` compara Ridge com e sem indicadores de feriados nacionais fixos e datas móveis, incluindo Carnaval, Sexta-Feira Santa e Corpus Christi. Com seleção em 2025 e teste de 1º a 25 de dezembro de 2026, sob atraso simulado de um dia, os sinais adicionais reduziram o MAE em **2,63% no Norte, 9,32% no Nordeste, 8,30% no Sul e 5,12% no Sudeste/Centro-Oeste**. Foram 19 origens sobrepostas por subsistema. O modelo do serviço permanece o original até confirmação em um período maior. O experimento não usa clima. Uma avaliação climática exige previsões meteorológicas históricas com emissão verificável para cada origem. Temperaturas observadas depois da origem não servem para validar esse cenário.

## Experimento com previsão meteorológica histórica

Usamos a [Previous Runs API da Open-Meteo](https://open-meteo.com/en/docs/previous-runs-api), modelo GFS, em Manaus, Recife, Porto Alegre e São Paulo como aproximações dos subsistemas. Para o dia de horizonte h, usamos a média de 24 previsões horárias com antecedência nominal de h dias. Assim, a última hora nominal de emissão é 23h da véspera do primeiro alvo, no fuso UTC−3. A API fornece a antecedência nominal. Ela não confirma a hora efetiva de chegada de cada arquivo naquele dia.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python avaliar_clima.py serie-ons-2026.csv --cache local/clima
```

Sobre as mesmas origens para ambas as variantes, selecionamos em 2025 e medimos dezembro de 2026. O clima reduziu o MAE no Norte em 16,15% e no Sudeste/Centro-Oeste em 12,45%. No Nordeste o erro aumentou 4,25%, e no Sul aumentou 25,32%. Em 2025, o candidato com clima foi selecionado para Sul e Sudeste/Centro-Oeste. Cada subsistema teve apenas 19 origens de teste em dezembro, já usado em um experimento de calendário. Mantivemos a Ridge do serviço. Os arquivos meteorológicos da execução, identificados por hash no [relatório](resultados-clima.json), não são redistribuídos.

### Monitoramento com referência congelada

Cada ponto novo registra a referência semanal a partir da carga conhecida na emissão. O relatório prospectivo compara Ridge e referência apenas nas mesmas observações com as duas previsões disponíveis. Separadamente, informa o MAE de todas as previsões elegíveis, mesmo para manifestos antigos que não registravam a referência. Os resultados distinguem o horizonte do modelo e a antecedência efetiva em dias, medida desde a emissão local, para evitar misturar previsões envelhecidas com previsões emitidas no prazo.

O workflow também compara a carga recém-obtida à versão anterior, informa alterações superiores a 0,000001 MW médio e publica um resumo no GitHub Actions. Os relatórios informam o tamanho da amostra e mantêm vazio quando ainda não há desfechos posteriores à emissão. A comparação pareada é descritiva, sem inferência de significância sobre origens sobrepostas.

### Critério operacional das faixas e retenção do histórico

O relatório separa os grupos por subsistema, atraso, horizonte, antecedência efetiva e configuração da faixa. Informa cobertura observada e largura média em MW médios. Para sinalizar revisão, exige pelo menos **30 faixas avaliadas no grupo** e cobertura observada abaixo do nominal menos **5 pontos percentuais**. Para a faixa nominal de 90%, o sinal começa abaixo de 85%. Este é um critério de triagem. Origens sobrepostas não dão garantia estatística e o sinal não altera o modelo automaticamente.

A branch `ons-history` preserva manifestos de emissão, recibos e relatórios por execução do GitHub Actions, sem incluir os arquivos brutos do ONS. A tarefa só escreve nessa branch e recusa sobrescrever arquivos históricos. O artefato rotativo mantém até 90 manifestos e os dados brutos das duas coletas mais recentes. Se o artefato expirar, a rotina recupera os manifestos recentes da branch. A comparação da revisão mais recente exige o CSV anterior. A branch não substitui cópias independentes para retenção de longo prazo.
