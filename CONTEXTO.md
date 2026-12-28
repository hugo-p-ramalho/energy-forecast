# Energy Forecast

Projeto 3 de 5. Etapas 1 e 2 concluídas. Fonte ONS diária de 2022 a 2025, 5.844 observações. Testes de importação, horizonte e atraso. Forecast avalia persistência, semana anterior e média de quatro semanas. Resultados reproduzíveis em dois cenários. Não houve uso de recurso pago. Saldo da janela de cinco horas indisponível.

Próxima etapa: comparar modelos treinados com cada referência, documentar origem dos atributos e reservar um período que não tenha sido usado para escolher detalhes do modelo. Testar primeiro com dados de publicação conhecida ou simular o atraso explicitamente.

Etapa 3 concluída. Ridge e HistGradientBoosting comparados com três referências. Seleção 2025, teste de jan–nov de 2026, atraso simulado de zero e um dia. Ridge escolhido em todos os subsistemas nos dois cenários. Artefato de métricas e cobertura versionados. O teste de 2026 já foi examinado e não deve ser reaproveitado para selecionar novas variantes. Próxima etapa: API ou formato consumível por outros sistemas, demonstração, testes ponta a ponta e documentação. Saldo de uso indisponível.

Etapa 4 concluída. API e cliente Python, previsão por snapshot, painel e captura real do ONS. Adicionado CSV sintético de estoque para testar reutilização. Testes validaram proteção, códigos HTTP e atraso de um dia. Chromium validou gráfico, série, sete linhas e largura de 360 px. Publicação externa não realizada.

Atualização de operação: ativação atômica e histórico de snapshots, fallback em falha, estado de atualização no painel/API, consulta em lote, faixas empíricas, auditoria de cobertura/viés/picos/feriados e Docker com CI. Dez testes locais passaram. O benchmark HTTP foi executado com dados ONS. A imagem Docker foi construída, mas o daemon local recusou iniciar o contêiner por falta de espaço. A coleta histórica futura e a execução remota do CI ainda não ocorreram. Saldo da janela de cinco horas indisponível.

Verificação final: executamos o conteúdo da imagem extraída em isolamento somente leitura como UID 10001. Com CSV real do ONS, saúde 200, acesso sem chave 401, lote autenticado de 28 previsões com faixas e painel 200. O Docker local ainda apresenta falta de espaço ao criar a camada do contêiner. Repositório remoto energy-forecast inexistente e integração recusou sua criação.

Publicação concluída no GitHub. A execução 52150338426 do commit 92fbebb passou nos testes, build Docker, inicialização e consulta HTTP. A alteração posterior é apenas de documentação.

Revisão independente: Ciência de Dados, Backend e DevOps. Corrigimos o corte de seleção/calibração sob atraso, a validação completa do manifesto, a retenção da chave na origem e a leitura por grupo no Docker. O CI passou a exigir 401 sem chave, consulta em lote, painel e UID 10001 com manifesto montado somente para leitura. A auditoria das faixas móveis cobriu 85/112 sem atraso e 90/112 com atraso. Doze testes locais passaram.

Melhorias operacionais: coleta real do ONS com horários, hashes e arquivos fonte, manifestos de previsões emitidas e avaliação prospectiva por horizonte. Primeiro arquivo preservado em local/prospectivo. Auditoria comparou janelas de 90 e 180 dias e calendário em 19 origens de dezembro. Mantivemos o modelo e a calibração padrão. Quatorze testes locais passaram. Validação prospectiva depende de observações futuras e clima depende de arquivo de previsões emitidas.

Adição de workflow diário da coleta com histórico limitado, avaliação de emissões válidas e teste local do empacotamento. Experimento climático com GFS Previous Runs, latência nominal de 1 a 7 dias, quatro capitais como aproximação, seleção em 2025 e 19 origens em dezembro de 2026. Resultados mistos. O modelo publicado permanece Ridge sem clima. O primeiro vintage ainda não permite medir o erro prospectivo.

Monitoramento ampliado: referência semanal gravada na emissão, métricas pareadas, separação entre horizonte e antecedência real, revisões em relação à coleta anterior e resumo no GitHub Actions. Nesta reexecução local, as 28 previsões foram arquivadas com a referência. A nova coleta repetiu as mesmas 4.364 observações, sem revisões acima da tolerância. A avaliação ainda não possui desfechos posteriores à emissão. Modelos preservados.

Monitoramento de faixas com largura média, grupo por janela de calibração e sinal apenas com pelo menos 30 faixas e margem de 5 pontos percentuais. Criado arquivo durável de previsões e relatórios em ons-history. A verificação local da rotina ainda encontrou 24 alvos futuros sem desfecho, com dados até 26/12/2026. A regra é descritiva e não troca o modelo.
