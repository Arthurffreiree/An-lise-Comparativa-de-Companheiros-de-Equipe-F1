# F1 Analysis — infraestrutura de dados do TCC

Projeto de análise de telemetria da Fórmula 1 para estudar curvas, padrões de
pilotagem e, futuramente, prever diferenças de desempenho entre companheiros de
equipe. **Esta versão implementa apenas coleta, armazenamento e cache.** Seleção,
limpeza e filtragem de voltas, engenharia de atributos e modelos de Machine
Learning serão etapas posteriores.

## Instalação

Use **Python 3.12**. A versão validada do FastF1 é 3.8.3, compatível com Python
3.12 ([pacote oficial](https://pypi.org/project/fastf1/3.8.3/)).

Na raiz do projeto, no Windows:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
```

No Prompt de Comando, a ativação é `.venv\Scripts\activate.bat`. Sem ativação,
também funciona `.venv\Scripts\python.exe -m pip install -e .`.

Linux/macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

O layout `src/` requer a instalação do pacote; não é necessário configurar PYTHONPATH.
Opcionalmente, instale o Ruff para verificar imports e formatação com
`python -m pip install -e ".[dev]"`.

Dependências diretas:

| Pacote | Finalidade |
| --- | --- |
| FastF1 `>=3.8.3,<3.9` | Sessões, calendário, voltas, telemetria, circuito e cache oficial |
| pandas `>=2.2,<3` | DataFrames e tipos temporais |
| pyarrow `>=18,<24` | Leitura e escrita de Parquet |
| Ruff, extra `dev` | Verificação de imports, estilo e formatação |

As faixas estão no `pyproject.toml`; não há arquivo de lock de dependências
transitivas. Os metadados de cada sessão registram a versão do FastF1 usada na coleta.

## Execução

Os exemplos abaixo são comandos de uma linha válidos na raiz do projeto.

```bash
python scripts/collect_data.py --season 2025 --round 16 --session Q
python scripts/collect_data.py --season 2025 --event Monza --session Q
python scripts/collect_data.py --season 2025 --round 16 --session Q --telemetry --drivers HAM LEC
python scripts/collect_data.py --season 2025 --round 16 --session Q --telemetry --drivers HAM LEC --force
python scripts/collect_data.py --season 2025 --all --session Q
python scripts/collect_data.py --help
```

Também é possível usar `f1-collect` ou `python -m f1_analysis.cli` com os mesmos
argumentos. `--round`, `--event` e `--all` são mutuamente exclusivos. Sessões aceitas:
`FP1`, `FP2`, `FP3`, `Q`, `Sprint`/`S`, `Race`/`R`, `SQ` e `SS`, quando existirem no
calendário. Nomes completos, como `Qualifying`, são convertidos ao código canônico.

Sem `--telemetry`, os fluxos de carro/posição não são carregados e nenhum Parquet
individual de telemetria é salvo. `--all` apenas percorre os GPs retornados pelo
calendário FastF1, excluindo testes de pré-temporada. Ele não habilita telemetria.

Com `--telemetry --drivers HAM LEC`, são persistidas apenas as voltas desses
pilotos. Números também são aceitos, por exemplo `--drivers 44 16`. **Usar
`--telemetry` sem `--drivers` solicita explicitamente todos os pilotos.** Não há
filtros de pista seca, validade, `IsAccurate`, push laps ou melhor volta.

O FastF1 baixa os fluxos de telemetria da sessão inteira quando `telemetry=True`;
o filtro de pilotos limita os arquivos do dataset, não os downloads da API.

As falhas de um GP, coletor ou volta são registradas e as demais operações
prosseguem. O resumo final distingue `success`, `skipped`, `partial` e `failed`.
Código de saída: `0` para sucesso/skip, `1` para falhas de coleta/infraestrutura e
`2` para argumentos inválidos. Um calendário indisponível também aparece no manifesto.

## Estrutura

```text
.
├── data/                           # criado automaticamente, ignorado pelo Git
│   ├── cache/fastf1/
│   ├── raw/
│   │   ├── sessions/
│   │   ├── laps/
│   │   ├── telemetry/
│   │   ├── circuits/
│   │   └── manifest.json
│   ├── processed/                  # reservado para etapas futuras
│   └── features/                   # reservado para etapas futuras
├── logs/                           # criado automaticamente, ignorado pelo Git
├── src/f1_analysis/
│   ├── cli.py
│   ├── collection/
│   │   ├── session_collector.py
│   │   ├── lap_collector.py
│   │   ├── telemetry_collector.py
│   │   ├── circuit_collector.py
│   │   ├── pipeline.py
│   │   └── manifest.py
│   ├── config/settings.py
│   └── utils/
│       ├── paths.py
│       ├── storage.py
│       └── logging.py
├── scripts/
│   └── collect_data.py
├── .gitignore
├── .python-version
├── README.md
└── pyproject.toml
```

As pastas de dados são materializadas na primeira coleta, inclusive `processed/`
e `features/`, que permanecem vazias nesta etapa. Não precisam de `.gitkeep`.

`config/settings.py` centraliza `PROJECT_ROOT`, `DATA_DIR`, `RAW_DATA_DIR`,
`PROCESSED_DATA_DIR`, `FEATURES_DATA_DIR`, `FASTF1_CACHE_DIR` e `LOG_DIR` usando
`pathlib.Path`. No checkout, o padrão é a raiz do projeto, independentemente do
diretório de execução. Para escolher outra raiz, use:

```bash
python scripts/collect_data.py --season 2024 --event Monza --project-root ./outra-coleta
```

Também existe a variável de ambiente `F1_ANALYSIS_ROOT`. Precedência:
`--project-root` > variável de ambiente > checkout > diretório atual, caso o
pacote esteja instalado fora do checkout. Importar a configuração não cria pastas.

## Cache e dataset persistente

**`data/cache/fastf1/`** é o cache oficial, habilitado por
`fastf1.Cache.enable_cache(...)` antes de acessar sessões ou calendário. Contém
respostas e objetos processados internamente pelo FastF1 para reutilização.

**`data/raw/`** é o dataset persistente e auditável do TCC. Os dados são os
fornecidos pelo FastF1, que já aplica seu próprio parsing e correções; não são
cópias byte a byte das respostas HTTP.

Exemplo para a classificação de Monza 2024, round 16:

```text
data/raw/sessions/season=2024/round=16/Q/session.json
data/raw/laps/season=2024/round=16/Q/laps.parquet
data/raw/telemetry/season=2024/round=16/Q/HAM/lap=12.parquet
data/raw/telemetry/season=2024/round=16/Q/RUS/lap=14.parquet
data/raw/circuits/season=2024/round=16/circuit.parquet
data/raw/manifest.json
```

Com `force=False`, os coletores reutilizam arquivos existentes; o circuito pode
ser completado automaticamente conforme a regra de `Distance` descrita abaixo.
Antes de carregar uma sessão, o pipeline verifica os artefatos básicos e, quando solicitada,
a existência de arquivos de todas as voltas dos pilotos escolhidos. Uma coleta
completa é ignorada sem chamar `get_session`/`Session.load`. Nomes previamente
resolvidos, local e nome oficial são lembrados no manifesto; uma grafia nova ou
um local associado a dois GPs precisa de resolução pelo FastF1. `--all` ainda
consulta o calendário com cache.

`--force` regenera os artefatos solicitados **mantendo o cache FastF1 ativo**.
Não significa forçar novos downloads nem remover arquivos de outros pilotos.
Artefatos ausentes são tentados novamente. A atualização automática de `Distance`
do circuito é a única exceção à preservação dos arquivos existentes sem `--force`.

JSON e Parquet são escritos em arquivo temporário no mesmo diretório e depois
substituídos atomicamente. Uma falha de escrita preserva a versão anterior. Não
há transação entre todos os artefatos; uma interrupção pode deixar a sessão
parcialmente coletada, e a próxima execução completa o que falta.

## Conteúdo e proveniência

Metadados incluem temporada, round, nome e nome oficial do evento, circuito,
país, local, sessão, data programada fornecida pelo FastF1, horário UTC de coleta
e versão da biblioteca. Campos indisponíveis são `null`; o nome de circuito vem
de `session_info.Meeting.Circuit.ShortName`, sem inferi-lo pelo local.

As voltas preservam **todas as colunas de `session.laps`**, inclusive colunas
extras, tempos, pneus, flags, voltas deletadas e passagens pelos boxes. Não se
salva o índice técnico do DataFrame; `DriverNumber` e `LapNumber` permanecem.
Parquet conserva timestamps, durações e valores nulos. Falhas de serialização
são explícitas; colunas incompatíveis não são descartadas silenciosamente.

Para ler dados locais:

```python
import pandas as pd

laps = pd.read_parquet("data/raw/laps/season=2024/round=16/Q/laps.parquet")
telemetry = pd.read_parquet(
    "data/raw/telemetry/season=2024/round=16/Q/HAM/lap=12.parquet"
)
```

### Telemetria sem interpolação

O coletor usa `lap.get_car_data(pad=0, interpolate_edges=False)` e
`lap.get_pos_data(pad=0, interpolate_edges=False)`. Calcula `Distance` com
`add_distance()` no fluxo de carro e empilha os dois fluxos com `pandas.concat`,
preservando timestamps e canais. Não chama `lap.get_telemetry()` para exportar
telemetria, porque essa função combina e interpola os fluxos
([implementação oficial do FastF1](https://github.com/theOehrly/Fast-F1/blob/v3.8.3/fastf1/core.py)).

| `DataStream` | Canais típicos presentes | Canais ausentes nessa amostra |
| --- | --- | --- |
| `car` | Speed, RPM, nGear, Throttle, Brake, DRS, Distance | X, Y, Z, Status |
| `pos` | X, Y, Z, Status | Canais de carro e Distance |

`Time`, `SessionTime`, `Date` e `Source` são preservados. `DataStream` identifica
explicitamente o fluxo, e `Season`, `Round`, `Session`, `Driver` e `LapNumber`
identificam cada linha. Timestamps iguais nos dois fluxos continuam como duas
amostras. Os canais ausentes ficam nulos, sem preenchimento, normalização,
alinhamento ou reamostragem. A distância é uma estimativa integrada da velocidade
pelo FastF1, sem criar amostras artificiais nas bordas da volta.

Se apenas um fluxo estiver disponível, ele é salvo e a ausência do outro é
registrada como falha parcial. Esse arquivo existente também obedece ao skip;
use `--force` para tentar completá-lo. Se ambos faltarem, nenhum arquivo vazio
é criado. O manifesto conserva o histórico dessas falhas.

### Circuito

`session.get_circuit_info()` fornece os marcadores de curvas. São preservadas
todas as colunas de `corners`, incluindo `Number`, `Letter`, `X`, `Y`, `Angle` e
`Distance`. Não são exportados marcadores de fiscais ou rotação nesta versão.

`Distance` dos marcadores é estimada internamente pelo FastF1 quando há
telemetria carregada; sem ela, normalmente fica nula. A API pública usa uma
volta de referência internamente para essa anotação. O projeto não implementa
seleção analítica de voltas nem detecção de curvas. Os marcadores são dados
manuais do MultiViewer, com precisão limitada para fins de visualização
([fonte oficial](https://github.com/theOehrly/Fast-F1/blob/v3.8.3/fastf1/mvapi/data.py)).

O circuito é compartilhado entre sessões do mesmo GP/temporada. Para decidir o
skip, consideramos o circuito completo somente quando **todas as curvas** possuem
`Distance` numérico, finito e não negativo. Um arquivo vazio é incompleto.
Calculamos o total de curvas, a quantidade de distâncias válidas e o percentual
de cobertura (`100 × válidas / total`; zero quando não há curvas).

- Circuito existente com 100% de cobertura: skip normal com `force=False`.
- Coluna ausente ou pelo menos uma curva sem distância válida: circuito incompleto.
- Em uma execução posterior com `--telemetry`, o pipeline permite carregar a
  sessão mesmo quando os demais arquivos já existem. Se houver telemetria
  suficiente e o FastF1 melhorar a cobertura, somente `circuit.parquet` é
  regenerado automaticamente, sem precisar de `--force`. Uma melhoria parcial
  pode ser salva, mas o estado permanece `incomplete` até atingir 100%.
- Sem telemetria carregada suficiente ou sem melhoria, o arquivo existente é
  mantido e a incompletude é registrada.
- Nunca substituímos um circuito por outro com menos curvas, menos distâncias
  válidas ou percentual de cobertura menor, **inclusive com `--force`**.
- `--force` força uma nova tentativa e permite regravar com cobertura igual ou
  melhor. O comportamento dos demais artefatos permanece igual.

Sem `--telemetry`, uma sessão com os arquivos já presentes pode continuar sendo
ignorada: o log avisa sobre o circuito incompleto, sem carregar telemetria apenas
para tentar completá-lo. O manifesto registra `artifacts.circuit_distance_status`
como `complete`, `incomplete` ou `missing`, preservando o campo `circuit` de existência.
O campo `artifacts.circuit_distance_coverage` registra `total`, `valid`, `percent`
e `complete` para o arquivo efetivamente mantido no disco.

## Manifesto e logs

`data/raw/manifest.json` contém:

- `schema_version`, `updated_at` e `sessions`, indexadas como `2024/16/Q`;
- nomes conhecidos, data da última coleta bem-sucedida e última tentativa;
- existência real de metadados, voltas, circuito e quantidade de arquivos de telemetria;
- `attempts`, histórico com horários UTC, solicitação, status e falhas;
- contexto de cada erro: temporada, round, sessão, operação e mensagem, além
  de piloto, volta e fluxo quando aplicável.

Um evento não resolvido mantém o nome solicitado e `round: null`. O status
`skipped` indica que arquivos existentes foram reutilizados; não apaga falhas
históricas e não certifica completude dos canais ou qualidade científica dos dados.

Logs do projeto e FastF1 vão ao terminal e a `logs/collection.log`, com rotação
de 5 MB e três backups. Corrupção do manifesto ou impossibilidade de gravá-lo
interrompe a execução com erro explícito para preservar a auditabilidade.

Execute **um processo de coleta por raiz de dados**. O manifesto não tem lock
para escritores concorrentes; também não valida checksum de cada arquivo
preexistente. Se um artefato externo estiver corrompido, regenere com `--force`.
GPs futuros ou sem suporte da API podem falhar e serão registrados, sem nomes
de GPs ou regras de disponibilidade hardcoded.

Dados, cache, logs, ambiente virtual e arquivos de ferramentas são ignorados
pelo Git. Faça backup do dataset persistente conforme as necessidades da pesquisa.

## Uso por Python

```python
from f1_analysis.collection.pipeline import collect_event
from f1_analysis.collection.session_collector import load_session
from f1_analysis.collection.telemetry_collector import collect_telemetry

# Pipeline completo, com manifesto, sem exportar telemetria por padrão.
result = collect_event(2025, "Monza", "Q")

# Coletores individuais: sessão carregada explicitamente com telemetria.
session = load_session(2024, "Monza", "Q", telemetry=True)
report = collect_telemetry(session, drivers=["HAM", "RUS"])
```

Os coletores individuais registram logs e retornam caminhos/relatório; o
pipeline é responsável por atualizar o manifesto. Para configurar terminal e
arquivo ao usar a biblioteca diretamente, chame
`configure_logging(Settings())`, de `f1_analysis.utils.logging` e
`f1_analysis.config.settings`.

A próxima etapa será **seleção, limpeza e filtragem das voltas de classificação**.
