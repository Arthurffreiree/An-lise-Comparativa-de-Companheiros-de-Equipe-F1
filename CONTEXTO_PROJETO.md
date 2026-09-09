# Contexto e histórico resumido — F1 Analysis

Última atualização: 2026-09-08.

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
6. Foi identificado que o raw atual não persiste os limites de Q1/Q2/Q3.
   A classificação permanece desconhecida quando faltam esses metadados.
7. Este resumo e `AGENTS.md` foram criados para facilitar a continuidade entre
   conversas, sem depender exclusivamente do histórico da aplicação.

## Estado implementado

- Python 3.12; layout `src/`, instalado com `python -m pip install -e .`.
- Dependências: FastF1 `>=3.8.3,<3.9`, pandas `>=2.2,<3`, pyarrow `>=18,<24`.
- `scripts/collect_data.py` chama `f1_analysis.cli` e a pipeline de coleta.
- `collection/` contém coletores de sessão, voltas, telemetria e circuito,
  além de pipeline e manifesto.
- `processing/qualifying_laps.py` implementa a preparação de Q.
  `processing/cli.py` recebe os argumentos de `scripts/process_qualifying.py`.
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

A coleta preserva todas as voltas, sem seleção de push laps. A exportação de
telemetria precisa ser solicitada explicitamente. Carro e posição são empilhados
com `DataStream`, sem interpolação; `Distance` é calculado no fluxo de carro.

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

## Pendência principal: limites de Q1/Q2/Q3

O raw atual de Monza tem `LapStartTime`, `Time` e outros tempos, mas seu
`session.json` não guarda os limites dos segmentos. Não inferir por ordem das
voltas, tamanho de pausas ou durações fixas de Q1/Q2/Q3.

O processador aceita `qualifying_segments` opcional no `session.json`, como
lista de objetos com `segment`, `start` e `end`. Tempos devem ser durações
textuais no mesmo relógio de `LapStartTime`, não horários UTC. Usa intervalos
`[start, end)`; out laps usam `PitOutTime` como referência temporal.

O coletor ainda não produz esse campo. Uma próxima mudança deverá persistir
limites efetivos e rotulados, usando informações de timing e transições de
`session.session_status`, considerando suspensões/reinícios. Não inventar
limites nem editar o raw manualmente para simular sua disponibilidade.

## Última validação manual

GP: Monza 2024, round 16, classificação. Resultado efetivamente salvo em
`data/processed/laps/season=2024/round=16/Q/qualifying_laps.parquet`:

| Medida | Resultado |
| --- | ---: |
| Voltas / colunas originais preservadas | 276 / 31 |
| Voltas com validade básica | 80 |
| Válidas para análise / push laps | 0 / 0 |
| Q1 / Q2 / Q3 conhecidos | 0 / 0 / 0 |
| Segmentos desconhecidos | 276 |
| DRY por composto SOFT | 276 |

Zero push decorre da ausência dos limites de Q no raw. Foram conferidos os
pilotos HAM/RUS/LEC/VER, tipos, valores, skip, force e `--all`. Os 40 arquivos
raw conservaram hashes e timestamps. Ruff passou; não foram adicionados testes.

Houve uma conferência adicional apenas em memória com os horários reais
Started/Finished do cache local de Monza, após inspecionar sua sequência sem
suspensões: Q1=119, Q2=89, Q3=53, desconhecido=15, candidatas=80, push=75.
Os 45 grupos piloto/segmento tiveram melhor ratio 1.0, e 5 candidatas não foram
push. HAM/RUS/LEC/VER tiveram 5/5/7/5 push laps nessa conferência.
**Esses números não são o conteúdo do Parquet salvo.** Os limites não foram
copiados para raw/processed, e não foi criado um leitor de cache no processador.

## Comandos úteis e retomada

```powershell
python scripts/collect_data.py --season 2024 --round 16 --session Q
python scripts/process_qualifying.py --season 2024 --round 16
python scripts/process_qualifying.py --season 2024 --round 16 --force
python scripts/process_qualifying.py --season 2024 --all
python -m ruff check src scripts
python -m ruff format --check src scripts
```

Sem ativar a venv no Windows, use `.venv\Scripts\python.exe` no lugar de `python`.

Para retomar em outra conversa: "Leia AGENTS.md, CONTEXTO_PROJETO.md e README.md
para recuperar o contexto. Depois, trabalhe na seguinte tarefa: ...".

O próximo passo técnico depende dos limites de Q persistidos. Processamento e
alinhamento espacial de telemetria, segmentação de curvas, comparação de pilotos,
features e ML ainda não foram implementados. A lista não autoriza iniciar essas
etapas sem uma solicitação do usuário.

## Histórico da aplicação

Neste computador foram encontrados arquivos de sessão JSONL em
`C:\Users\Arthu\.codex\sessions`. Eles são registros locais da aplicação;
este documento conserva um resumo portátil do projeto. Não foi feita uma
exportação integral da conversa ou um backup externo nesta tarefa.

O Codex CLI permite retomar conversas salvas com `codex resume`, se instalado.
O arquivo `AGENTS.md` é o mecanismo documentado para instruções do projeto.
Referências oficiais: [retomar conversas](https://learn.chatgpt.com/docs/codex/cli)
e [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md).
