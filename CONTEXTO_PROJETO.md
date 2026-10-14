# Contexto e histórico resumido — F1 Analysis

Última atualização: 2026-09-09.

Este arquivo conserva o contexto de trabalho do TCC para retomadas em outra
conversa. É um resumo de decisões e resultados, não uma transcrição integral
do chat. O [README](README.md) documenta o uso; o código define o comportamento
implementado. Confirme o estado dos arquivos antes de tratar números históricos
como resultados atuais.

## Objetivo e preferências

O TCC estuda telemetria da Fórmula 1, curvas e padrões de pilotagem, com possível
comparação futura entre companheiros de equipe e modelos de desempenho.

O desenvolvimento ocorre por etapas. O usuário prefere estrutura simples,
explicações em português e, por enquanto, nenhum teste automatizado ou smoke
test. A validação é manual; Ruff permanece como ferramenta opcional de estilo,
imports e formatação.

## Histórico das decisões

1. Foi construída a infraestrutura de coleta, cache oficial FastF1,
   armazenamento Parquet/JSON, manifesto, logs e CLI.
2. A pedido do usuário, foram removidos a suíte de testes, o script de smoke,
   suas dependências e os artefatos relacionados. Não os recriar por padrão.
3. Foi corrigido o skip de circuitos com `Distance` incompleto: uma coleta
   posterior com telemetria pode melhorar somente o circuito sem force global.
4. A completude passou a exigir distância válida em todas as curvas. A proteção
   impede substituir o circuito por outro com cobertura pior, inclusive com
   `--force`; o manifesto registra quantidade e percentual de cobertura.
5. Foi implementada a preparação local das voltas de classificação em um módulo
   separado, preservando todas as linhas e acrescentando flags e motivos.
6. Na implementação inicial, foi identificado que o raw não persistia os limites
   de Q1/Q2/Q3. A classificação ficava desconhecida por falta desses metadados.
7. Este resumo e `AGENTS.md` foram criados para facilitar a continuidade entre
   conversas, sem depender exclusivamente do histórico da aplicação.
8. A coleta de Q passou a persistir cortes do timing/status e a enriquecer JSON
   antigo sem force. Monza 2024 foi atualizada e reprocessada localmente: agora
   há 80 candidatas e 75 push laps efetivamente salvas. O processador não mudou.
9. Foi implementada a coleta seletiva de telemetria, consumindo exclusivamente
   IsPushLap do processed. Monza 2024 agora tem car/pos para suas 75 push laps.
   A coleta genérica permanece disponível, e nenhuma seleção científica mudou.

## Estado implementado

- Python 3.12; layout `src/`, instalado com `python -m pip install -e .`.
- Dependências: FastF1 `>=3.8.3,<3.9`, pandas `>=2.2,<3`, pyarrow `>=18,<24`.
- `scripts/collect_data.py` chama `f1_analysis.cli` e a pipeline de coleta.
- `collection/` contém coletores de sessão, voltas, telemetria e circuito,
  além de pipeline e manifesto.
- `collection/qualifying_segments.py` concentra extração e validação dos limites
  de Q, incluindo o adaptador isolado ao atributo privado do FastF1.
- `processing/qualifying_laps.py` implementa a preparação de Q.
  `processing/cli.py` recebe os argumentos de `scripts/process_qualifying.py`.
- `collection/push_telemetry_collector.py` consome a seleção local e registra a
  coleta no manifesto. `push_telemetry_cli.py` recebe os argumentos de
  `scripts/collect_push_telemetry.py`, incluindo `--all` baseado no processed.
- `config/settings.py` centraliza caminhos e raízes alternativas.
- `utils/` fornece caminhos, escrita atômica e logging reutilizados.

| Pasta | Finalidade |
| --- | --- |
| `data/cache/fastf1` | Cache interno oficial, separado do dataset do TCC |
| `data/raw` | Dados preservados da coleta e manifesto |
| `data/processed/laps` | Voltas de Q com decisões metodológicas |
| `data/features` | Reservada para etapas futuras |
| `logs` | Logs; processamento também usa `collection.log` |

Dados, cache, logs e ambiente virtual estão ignorados pelo Git. Esses dados
não acompanham automaticamente uma cópia apenas dos arquivos versionados.

## Regras importantes a preservar

### Coleta e circuito

A coleta genérica preserva todas as voltas, sem seleção de push laps. A exportação
de telemetria precisa ser solicitada explicitamente. O novo fluxo seletivo usa
as decisões já salvas no processed. Ambos empilham carro e posição com
`DataStream`, sem interpolação; `Distance` é calculado no fluxo de carro.

O circuito é compartilhado pelas sessões do mesmo GP/temporada. `complete`
exige arquivo não vazio e `Distance` numérico, finito e não negativo em todas
as curvas. Não substituir por menos curvas, menos distâncias válidas ou menor
percentual, mesmo com force. Melhorias parciais continuam `incomplete`.

### Processamento de classificação

O processamento lê apenas raw local de Q e não carrega sessões, cache ou
telemetria. Todas as linhas e colunas originais são preservadas. Arquivo
processed existente faz skip; `--force` regenera apenas a saída processada.
`--all` descobre somente rounds com `Q/laps.parquet` local.

`IsBasicValid` considera exclusões de voltas deletadas, imprecisas, com boxes,
tempo ausente/não positivo, piloto ausente, voltas geradas pelo FastF1 e bandeiras.
Dados essenciais desconhecidos também impedem aprovação. `TrackStatus` usa
os códigos conferidos no FastF1 3.8.3: 2 amarela, 4 SC, 5 vermelha, 6/7 VSC;
1 é pista liberada e códigos sem semântica conhecida são excluídos.

`TrackCondition` usa slicks conhecidos (SOFT/MEDIUM/HARD) como indício de DRY;
INTERMEDIATE/WET ou Rainfall verdadeiro indicam WET. Compostos desconhecidos
ficam UNKNOWN sem outra evidência. DRY por composto é uma inferência e sua
origem é registrada; não comprova a condição meteorológica.

`IsValidForAnalysis` exige validade básica, segmento conhecido e DRY.
`IsPushLap` acrescenta `LapTime <= melhor candidata do piloto/segmento × 1.02`.
O threshold é configurável; 102% é um parâmetro inicial de pesquisa.
Uma volta válida pode não ser push. O ratio é calculado somente nas candidatas.
Os motivos de invalidade são acumulados em `ExclusionReason`.

## Limites de Q1/Q2/Q3 implementados

A coleta de `Q` grava `qualifying_segments` no `session.json`, como lista de
objetos `segment`/`start`/`end`. As durações textuais usam o mesmo relógio de
`LapStartTime` e `PitOutTime`, com intervalos `[start, end)`. O processador
permanece local e usa `PitOutTime` para atribuir out laps.

A fonte preferida é `timing_split_times`: `_timing_starts()` é o único ponto de
acesso a `session._session_split_times`. A implementação local do FastF1 3.8.3
foi inspecionada: o parser usa o contador de `BestLapTimes`, produz cortes
aproximados de Q2/Q3 e define o início de Q1 como zero. Esses cortes particionam
voltas; não são necessariamente os instantes de pista liberada. A sentinela
interna de um dia representa segmento ausente, nunca uma duração a exportar.

Sem timing utilizável, o fallback `session_status` segue Started/Aborted/Finished:
Started após Aborted continua o mesmo segmento; Finished limpa a suspensão e
permite que um Started posterior abra o seguinte. A suspensão fica dentro de um
único intervalo. Transições ambíguas são recusadas no fallback. Timing que omita
segmentos identificáveis por status também cede ao fallback.

Cada intervalo acaba no início do seguinte; o último usa o último timestamp de
status, como no FastF1, exigindo um estado final Finished/Finalised/Ends/Aborted.
Podem existir só um ou dois segmentos. Fonte ou encerramento indisponíveis geram
lista vazia e `qualifying_segments_source: unavailable`, com aviso. Um histórico
que omita completamente um segmento pode continuar ambíguo; a integridade dos
dados de origem limita o fallback. Não estimar por durações regulamentares,
ordem das voltas ou gaps. Não editar raw manualmente para fabricar limites.

O JSON guarda também `qualifying_segments_source`, uma lista mínima de
`session_status` (`time`/`status`), `qualifying_segments_collected_at` e
`qualifying_segments_fastf1_version`. O enriquecimento sem force preserva os
demais campos e sua proveniência original. A pipeline detecta limites ausentes,
vazios ou inválidos e fonte ausente, permitindo nova carga normal sem telemetria.
Com intervalos válidos e fonte registrada, volta ao skip sem carregar FastF1.
Não exige três segmentos para skip. Intervalos já aceitos requerem `--force`
para revisão após correção na fonte; extração indisponível não apaga limites
válidos anteriores, mesmo com force. Outras modalidades de sessão não mudaram.

## Validação manual: Monza 2024

GP: Monza 2024, round 16, classificação. Resultado efetivamente salvo em
`data/processed/laps/season=2024/round=16/Q/qualifying_laps.parquet`:

| Medida | Resultado |
| --- | ---: |
| Voltas / colunas originais preservadas | 276 / 31 |
| Voltas com validade básica | 80 |
| Válidas para análise / push laps | 80 / 75 |
| Q1 / Q2 / Q3 conhecidos | 123 / 94 / 59 |
| Segmentos desconhecidos | 0 |
| DRY por composto SOFT | 276 |

Em 2026-09-09, a coleta usou o cache oficial em modo offline e não carregou
telemetria. Foram persistidos no JSON, com fonte `timing_split_times`:

| Segmento | start | end |
| --- | --- | --- |
| Q1 | `0 days 00:00:00` | `0 days 00:38:01.643000` |
| Q2 | `0 days 00:38:01.643000` | `0 days 01:01:02.199000` |
| Q3 | `0 days 01:01:02.199000` | `0 days 01:18:38.355000` |

As 11 transições de status também foram salvas. O último corte é o timestamp
de Finalised/Ends. A coleta sem force modificou apenas esse JSON e o manifesto
entre os 79 arquivos raw encontrados. A segunda coleta fez skip sem carregar a
sessão e alterou somente o registro da tentativa no manifesto. Os demais raw,
inclusive Monza 2026, conservaram hashes/timestamps.

`process_qualifying.py --season 2024 --round 16 --force` foi executado com conexões
de rede bloqueadas, retornou 0 e salvou o resultado acima. As 31 colunas raw
conservaram valores e tipos, e nenhum arquivo/manifesto raw mudou no processamento.
Ruff passou; não foram criados testes automatizados.

A comparação por piloto/número de volta coincide com
`session.laps.split_qualifying_sessions()` nas 276 voltas. A conferência antiga
com intervalos Started/Finished, somente em memória, tinha 119/89/53 e 15
desconhecidas. Foi reproduzida para investigar a diferença: as 15 são in laps
iniciadas após Finished (4/5/6 por segmento), e todas continuam inválidas. As
80 candidatas e a identidade das 75 push laps são as mesmas. HAM/RUS/LEC/VER têm
5/5/7/5 push laps; os 45 grupos piloto/segmento têm melhor ratio 1.0, e 5
candidatas não são push. **Os 75 push agora estão efetivamente no Parquet salvo.**

Out laps de HAM/RUS/LEC/VER foram inspecionadas nas duas transições. HAM volta 7:
LapStartTime=00:31:22.787, PitOutTime=00:44:06.291, Q2. HAM volta 13:
LapStartTime=00:57:51.096, PitOutTime=01:04:39.678, Q3. A ancoragem por PitOutTime
foi preservada. Uma nova carga sem telemetria perde LapStartDate no objeto
FastF1 em memória, mas os demais valores coincidem; o Parquet raw com essa
coluna preenchida foi preservado pelo skip, sem regressão.

O fallback foi conferido apenas em memória, ocultando os splits no objeto da
sessão e usando os status reais: 123/94/59, 80 candidatas e 75 push, compatíveis
com o FastF1 em fallback. Monza não tem red flags; a lógica de reinícios foi
revisada contra o código da versão 3.8.3, mas não validada empiricamente numa
sessão interrompida nesta tarefa.

## Execução manual: Monza 2026, round 13, Q

Em 2026-09-09, a pedido do usuário, foram executados os comandos:

```powershell
.venv\Scripts\python.exe scripts/collect_data.py --season 2026 --round 13 --session Q --telemetry --drivers BOR HUL
.venv\Scripts\python.exe scripts/process_qualifying.py --season 2026 --round 13 --force
```

Ambos retornaram 0. A coleta reutilizou os dados FastF1 disponíveis no cache,
enriqueceu o JSON de 2026 com fonte `timing_split_times`, preservou os Parquets
existentes de voltas/circuito pelo skip e gravou 24 arquivos novos de telemetria:
BOR e HUL, voltas 1 a 12 de cada piloto, sem falhas. A exportação inclui todas
essas voltas; aquela execução precedeu a implementação da coleta seletiva.

Limites efetivamente persistidos em
`data/raw/sessions/season=2026/round=13/Q/session.json`:

| Segmento | start | end |
| --- | --- | --- |
| Q1 | `0 days 00:00:00` | `0 days 00:37:23.459000` |
| Q2 | `0 days 00:37:23.459000` | `0 days 00:59:23.328000` |
| Q3 | `0 days 00:59:23.328000` | `0 days 01:17:26.091000` |

O JSON contém 11 transições de status, sem Aborted. O processamento local
salvou `data/processed/laps/season=2026/round=13/Q/qualifying_laps.parquet` com
307 voltas: Q1=147, Q2=100, Q3=60, desconhecidas=0, validade básica=103,
válidas para análise=103 e push=96. As 31 colunas originais conservaram valores
e tipos. As 307 voltas ficaram DRY por composto, sem confirmação meteorológica;
o threshold continua 1.02.

| Piloto | Arquivos de telemetria | Amostras car / pos | Voltas Q1 / Q2 / Q3 | Válidas / push |
| --- | ---: | ---: | --- | --- |
| BOR | 12 | 9280 / 9468 | 6 / 6 / 0 | 4 / 4 |
| HUL | 12 | 9292 / 9482 | 6 / 6 / 0 | 4 / 4 |

Para ambos, as push laps são 2 e 5 em Q1, 8 e 11 em Q2. Foram lidos os 24
Parquets para conferir que todos contêm os fluxos car/pos e identidades coerentes
de temporada, round, sessão, piloto e volta. Esses são resultados dos arquivos
salvos, disponíveis para a validação manual do usuário. Nenhum módulo de código
ou teste automatizado foi criado ou alterado nesta execução.

## Coleta seletiva de telemetria implementada

`scripts/collect_push_telemetry.py --season YYYY --round RR` lê exclusivamente
`processed/laps/season=YYYY/round=RR/Q/qualifying_laps.parquet` e solicita somente
IsPushLap=True. Não recebe `--drivers`, não recalcula nenhuma decisão científica
e não escreve processed, session.json, raw laps ou circuito. Usa a configuração
de caminhos existente, com `--project-root` e F1_ANALYSIS_ROOT.

Antes de carregar FastF1, valida o esquema e cada push lap: IsPushLap booleano
sem nulos; LapNumber inteiro positivo (12.0 é aceito); QualifyingSegment em
Q1/Q2/Q3; DriverNumber ou Driver; flags IsValidForAnalysis, IsBasicValid e
IsAccurate verdadeiras, quando presentes. Ausência das flags redundantes gera
aviso; violação, identidade inconsistente ou duplicata rejeita a volta, sem
corrigir o processed. Duplicatas True/False da mesma identidade também são
recusadas. Season/Round/Session, quando presentes no processed, são conferidos.

O match prefere DriverNumber + LapNumber. Driver é complemento e fallback só
quando não há número no processed. Zero/múltiplos matches geram
missing_selected_lap/ambiguous_selected_lap, sem escolher arbitrariamente.
Identificadores complementares podem ser resolvidos pelo FastF1 para proveniência;
duplicatas reveladas por aliases após a carga são recusadas antes da extração.

Reutiliza raw_lap_telemetry(), get_car_data/get_pos_data com pad=0 e
interpolate_edges=False, Distance no car, concat sem merge/interpolação e escrita
atômica. Os tipos temporais não mudam. FastF1 pode carregar os streams da sessão
inteira internamente; apenas a persistência é seletiva. Nenhuma segunda árvore
de telemetria foi criada.

Novos arquivos acrescentam DriverNumber, QualifyingSegment e PushLapThreshold
às identidades Season/Round/Session/Driver/LapNumber. Arquivos genéricos antigos
são reutilizáveis, com a proveniência da seleção atual registrada por volta no
manifesto. A existência de arquivo não determina a seleção científica. Segmento
ou threshold antigos em telemetria descrevem sua coleta original.

Sem force, cada arquivo existente faz skip, após inspeção da identidade e dos
streams. Complete exige car e pos; partial indica um só; failed registra rejeição,
dados inválidos, nenhum stream ou falha da operação. A classificação não certifica
qualidade de todos os canais. Parcial existente também faz skip, com aviso de
--force. Force regrava apenas a seleção vigente. Nenhum antigo fora da seleção é
apagado. Ausência de ambos os streams não produz Parquet vazio; falha de escrita
preserva a versão anterior.

Sem push laps ou sem arquivos pendentes, não há carga FastF1. --all descobre
apenas rounds com processed de Q local e continua após falhas individuais.
Ausência/falha de processed ou carga é registrada; o coletor não baixa/processa
GPs para criar sua própria entrada. Erro no manifesto interrompe o lote.

Retorno e manifesto registram selected_laps/selected_drivers, already_available
(completas reutilizadas), skipped (todos os arquivos reutilizados), collected
(arquivos escritos, inclusive parciais), available (completas verificadas),
partial, failed, missing_selected_laps e ambiguous_selected_laps. Ações e
disponibilidade são contadores sobrepostos. selection_path/selection_sha256 e
selection_threshold identificam a entrada consumida. O manifesto guarda registros
por volta no histórico de attempts com operation=push_telemetry e um resumo
compacto na entrada da sessão. Esse resumo é uma fotografia datada, não fonte
da seleção. Um processo de coleta por raiz continua sendo obrigatório.

## Última validação manual: coleta seletiva de Monza 2024

Executada em 2026-09-09 com FastF1 3.8.3 e cache offline. O processed tinha 276
voltas, 80 válidas e 75 push laps de 20 pilotos, threshold 1.02, sem violações.
Hash consumido: `ebc371c6986afd7df97fc02f66a008101787d7e01c70e03191bf07941d4fd60b`.

| Execução | Selecionadas | Já completas reutilizadas | Gravadas | Completas | Partial / failed / missing / ambiguous |
| --- | ---: | ---: | ---: | ---: | --- |
| Primeira sem force | 75 | 10 | 65 | 75 | 0 / 0 / 0 / 0 |
| Repetição sem force | 75 | 75 | 0 | 75 | 0 / 0 / 0 / 0 |
| Force | 75 | 0 | 75 | 75 | 0 / 0 / 0 / 0 |
| --all 2024 | 75 | 75 | 0 | 75 | 0 / 0 / 0 / 0 |

Push laps por piloto: ALB=6, ALO=3, BOT=1, COL=1, GAS=4, HAM=5, HUL=5,
LEC=7, MAG=3, NOR=4, OCO=4, PER=5, PIA=5, RIC=3, RUS=5, SAI=5, STR=1,
TSU=1, VER=5, ZHO=2. A inspeção manual conferiu as voltas de HAM/RUS/VER
(Q1: 2; Q2: 8,11; Q3: 14,17) e LEC (Q1: 2,5; Q2: 8,11,14; Q3: 17,20).

Havia 36 arquivos de telemetria: 10 selecionados e 26 não selecionados. Foram
criados exatamente 65 arquivos ausentes da seleção, sem novas voltas não push.
Os 26 antigos fora da seleção mantiveram hashes/timestamps em todas as execuções,
inclusive force. Agora há 101 arquivos em raw/telemetry/.../2024/16/Q: 75
selecionados e os 26 antigos preservados. O manifesto distingue essa população.

Os 75 Parquets foram lidos para conferir streams, identidade e tipos de Time,
SessionTime e Date; Distance permaneceu nula em pos. A repetição fez skip com a
função de carregamento FastF1 bloqueada durante a conferência. Force alterou
exatamente as 75 telemetrias selecionadas e o manifesto, sem criar/remover
arquivos. --all encontrou somente round 16 no processed de 2024.

Todos os processed, raw laps, circuitos e session.json mantiveram hashes e
timestamps. Os dados de 2026 não foram alterados nesta coleta seletiva. Os
resultados acima foram efetivamente persistidos e auditados no manifesto;
não são apenas uma simulação em memória. Após force, as oito colunas de
identidade/proveniência foram conferidas nos 75 Parquets, sem inconsistências.
Ruff check e format --check passaram nos 24 arquivos Python. Nenhum teste
automatizado foi criado.

## Comandos úteis e retomada

```powershell
python scripts/collect_data.py --season 2024 --round 16 --session Q
python scripts/process_qualifying.py --season 2024 --round 16
python scripts/process_qualifying.py --season 2024 --round 16 --force
python scripts/process_qualifying.py --season 2024 --all
python scripts/collect_push_telemetry.py --season 2024 --round 16
python scripts/collect_push_telemetry.py --season 2024 --round 16 --force
python scripts/collect_push_telemetry.py --season 2024 --all
python -m ruff check src scripts
python -m ruff format --check src scripts
```

Sem ativar a venv no Windows, use `.venv\Scripts\python.exe` no lugar de `python`.

Para retomar em outra conversa: "Leia AGENTS.md, CONTEXTO_PROJETO.md e README.md
para recuperar o contexto. Depois, trabalhe na seguinte tarefa: ...".

Monza 2024 já tem os streams car/pos das 75 push laps atuais, suficientes como
entrada para a próxima etapa de alinhamento e reamostragem espacial. Processamento
espacial, segmentação de curvas, comparação de pilotos, features e ML ainda não
foram implementados. A lista não autoriza iniciar essas etapas sem solicitação.

## Histórico da aplicação

Neste computador foram encontrados arquivos de sessão JSONL em
`C:\Users\Arthu\.codex\sessions`. Eles são registros locais da aplicação;
este documento conserva um resumo portátil do projeto. Não foi feita uma
exportação integral da conversa ou um backup externo nesta tarefa.

O Codex CLI permite retomar conversas salvas com `codex resume`, se instalado.
O arquivo `AGENTS.md` é o mecanismo documentado para instruções do projeto.
Referências oficiais: [retomar conversas](https://learn.chatgpt.com/docs/codex/cli)
e [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md).
