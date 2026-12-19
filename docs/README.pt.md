> Original working README of the course project (Portuguese), kept for reference: it has the full run guide,
> expected outputs and troubleshooting. The project brief and validation guide it mentions are not included in this public version.

# Nazaré big-wave telemetry — SIC 2026/27

Plataforma de dados em tempo real para uma bateria de surf de ondas gigantes na Nazaré (trabalho prático de Sistemas de Informação na Cloud, LIACD). Um simulador publica a telemetria dos atletas, a boia e as notas dos juízes no **Kafka**; o nosso **scoring engine** calcula janelas de 30 s, leituras atrasadas e a classificação; o **Telegraf** leva tudo para o **InfluxDB 3**, que dispara **alarmes** para um webhook; o **Grafana** mostra a bateria em direto.

```
┌─ field (internal, sem saída) ─────────────────────────────────┐
│ simulator ── telemetria, boia, notas, controlo ──▶ kafka:9092 │
│ probe ┈┈┈ verifica que só o kafka:9092 é alcançável           │
└───────────────────────────────────────────────────────────────┘
                               │ kafka (ponte field ↔ stream)
                               ▼
┌─ stream ──────────────────────────────────────────────────────┐
│ kafka :9094 (8 tópicos) ◀┈┈ kafka-init (job: cria os tópicos) │
│   ├── telemetria, boia, notas, controlo ──▶ scoring-engine    │
│   ◀── janelas, late, leaderboard ────────── scoring-engine    │
│   ◀── platform.metrics ──────────────────── telegraf-edge     │
│   └── 7 tópicos ──▶ telegraf-ingest                           │
└───────────────────────────────────────────────────────────────┘
                               │ telegraf-ingest (ponte stream ↔ storage)
                               ▼ escrita
┌─ storage ─────────────────────────────────────────────────────┐
│ influxdb3-core :8181 ◀┈┈ influxdb3-init, alarms-init (jobs)   │
│   ├── triggers ──▶ notifier ──▶ webhook (alertas)             │
│   ├── SQL ──▶ grafana :3000 (dashboard provisionado)          │
│   └── SQL ──▶ explorer :8888                                  │
└───────────────────────────────────────────────────────────────┘
Mais nada da plataforma atravessa zonas (o verify, um job de verificação, liga
stream e storage). ┈┈ = jobs e probe. Portas = as publicadas no anfitrião.
```

Tudo corre com **um só comando** depois de gerar o token: `docker compose up -d --build` cria os tópicos, a base de dados, as tabelas, os triggers dos alarmes e o dashboard, sem nenhum passo numa interface.

## Requisitos

- **Docker Desktop** (Windows, macOS) ou **Docker Engine com o plugin Compose v2** (Linux), com cerca de **8 GB de memória** atribuídos ao Docker.
- **Portas livres em `127.0.0.1`:** 9094 (Kafka), 8181 (InfluxDB), 8888 (Explorer), 3000 (Grafana).
- **Internet no primeiro arranque:** para descarregar as imagens e para o job `alarms-init`, que vai buscar os plugins dos alarmes ao GitHub e os pacotes Python ao PyPI.
- **Não é preciso Python, Kafka nem InfluxDB no computador:** o token, o simulador, o probe e o `verify` correm em contentores.
- Os comandos correm a partir da **pasta raiz do projeto** (a que tem o `compose.yaml`). No Windows use o **PowerShell**; o `cmd.exe` não é suportado (a sintaxe de `${PWD}` é diferente).
- **Linux:** o utilizador tem de estar no grupo `docker` (ou usar `sudo` antes de cada comando `docker`). O token é criado por um contentor que corre como root, por isso `token.env` e `secrets/` ficam com dono root: lê-los funciona, e para os substituir use o próprio comando do token com `--force` (secção 7), que também corre como root.

Imagens usadas (versões fixas): `bitnamilegacy/kafka:4.0.0-debian-12-r10`, `influxdb:3.12-core`, `influxdata/influxdb3-ui:1.11.0`, `telegraf:1.40`, `grafana/grafana-oss:12.4.3`; as nossas (`nazare-*:1.0`) são construídas localmente pelo `--build`. Todas existem para `amd64` e `arm64` (testado num Mac Apple Silicon).

### Windows: line endings

Os scripts `.sh` correm dentro de contentores Linux e têm de ter fins de linha **LF**. O `.gitattributes` do projeto garante isso num `git clone` e num `git archive`; o perigo é um editor ou uma ferramenta convertê-los para CRLF. O sintoma é enganador: o job falha com `$'\r': command not found` ou `bad interpreter`, e não com uma mensagem sobre line endings.

```powershell
# Windows PowerShell: deve imprimir False (o .sh não tem CRLF)
(Get-Content -Raw scripts/setup/setup.sh).Contains("`r")
```
```bash
# macOS / Linux: deve imprimir 0
grep -c $'\r' scripts/setup/setup.sh
```

Se der `True` (ou um número maior que 0), volte a obter o projeto a partir do zip ou do repositório, sem o abrir antes num editor que converta os fins de linha. Num clone com Git não é preciso mudar nada: o `.gitattributes` do repositório força LF no checkout, seja qual for o `core.autocrlf`.

## Arrancar a partir de uma cópia limpa

### 1. Token (o único passo antes do arranque)

```powershell
# Windows PowerShell
docker run --rm -v "${PWD}:/work" -w /work python:3.12-slim python scripts/make_token.py
```
```bash
# macOS / Linux
docker run --rm -v "$PWD:/work" -w /work python:3.12-slim python scripts/make_token.py
```

Resultado esperado: `Wrote secrets/admin-token.json and token.env`, seguido do token de administração (`apiv3_…`). Esse token dá acesso total ao InfluxDB: **não o cole em commits, issues ou chats**. Os dois ficheiros estão no `.gitignore` e nunca vão para o repositório nem para o zip.

Se responder `already exists`, há um token de uma execução anterior, e **serve**: o servidor adota o ficheiro no primeiro arranque com volumes vazios (por exemplo depois de `docker compose down -v`) e continua a usá-lo enquanto os volumes existirem. Use `--force` só junto com `docker compose down -v` (secção 7).

### 2. Arranque

```
docker compose up -d --build
docker compose ps -a
```

A primeira vez demora alguns minutos (descarrega as imagens e constrói as nossas). Resultado esperado no `ps -a`:

| Serviço | Estado esperado |
|---|---|
| `kafka-init`, `influxdb3-init`, `alarms-init` | `Exited (0)` (jobs de uma só vez; o `alarms-init` pode demorar um pouco a descarregar os plugins) |
| `kafka`, `influxdb3-core`, `scoring-engine`, `telegraf-ingest`, `telegraf-edge`, `grafana`, `webhook`, `influxdb3-explorer` | `Up` (nenhum em `Restarting`) |

Os jobs correm em **cada** `up` e são idempotentes. Para o confirmar, repita:

```
docker compose up -d
docker compose ps -a
```

Os três jobs voltam a ficar `Exited (0)`. Se um job falhar: `docker compose logs <job>`; se um serviço estiver em `Restarting`: `docker compose logs <serviço>`.

### 3. Isolamento das zonas (opcional)

```
docker compose --profile tools run --rm probe
```

Resultado esperado: todas as linhas com `"as_designed": true`. A partir da zona `field` só o `kafka:9092` responde; os outros serviços nem têm nome (`name-not-resolved`).

### 4. Uma bateria

```
docker compose --profile run run --rm simulator --seed 2026 --heat-minutes 10 --speedup 4
```

- `--seed` escolhe o cenário (atletas, ondas, atrasos, o atleta silencioso…); na defesa é anunciada uma seed desconhecida.
- `--heat-minutes` é a duração da bateria (no mínimo 5).
- `--speedup 4` envia a bateria 4 vezes mais depressa: 10 minutos de bateria em cerca de 2 minutos e meio. As horas dos eventos continuam a ser as de uma bateria real, por isso ficam **à frente do relógio** (ver o Grafana, abaixo).

Resultado esperado: `will send … messages; unique telemetry readings = …` e, no fim, `done: … messages sent`.

**Uma bateria por plataforma:** o `verify` espera uma só bateria no Kafka e no InfluxDB. Para correr outra (outra seed, ou a mesma outra vez), recomece do zero (secção 7).

### 5. Verificação

Espere **1 a 2 minutos** depois de a bateria acabar (as últimas janelas só fecham quando o relógio de eventos passa o fim da janela mais 20 s) e use **a mesma seed e a mesma duração** do simulador:

```
docker compose --profile tools run --rm verify --seed 2026 --heat-minutes 10
```

Resultado esperado: `[PASS]` em K1–K4 (Kafka) e I1–I3 (InfluxDB); A1–A3 (alarmes) e G1 (dashboard) também devem passar. Se alguma coisa falhar logo a seguir à bateria, espere mais um minuto e repita antes de concluir que há um erro.

### 6. Onde ver

| O quê | Onde |
|---|---|
| **Dashboard** "Nazare heat - live" | <http://localhost:3000>. Abre logo, em modo de leitura; para editar, entre com `admin` / `nazare-lab` (pode mudar a password com a variável `GRAFANA_ADMIN_PASSWORD` antes do `up`). |
| **Explorer** do InfluxDB (consultas SQL) | <http://localhost:8888>. Já aponta para a base `nazare`; pede o token, que está em `token.env` (`Get-Content token.env` no PowerShell, `cat token.env` em macOS/Linux; é o valor depois de `INFLUX3_TOKEN=`). O SQL de cada painel está em [`dashboard/queries.sql`](dashboard/queries.sql). |
| **Alarmes** recebidos | `docker compose logs webhook` (cada alerta é um POST com `{"message": "…"}`) |
| Estado dos serviços | `docker compose ps -a`, `docker compose logs <serviço>` |

O intervalo de tempo do dashboard vai, por omissão, de *30 minutos atrás* a *10 minutos à frente*, porque com `--speedup` as horas dos eventos ficam no futuro. Se um painel disser "No data", alargue o intervalo no canto superior direito.

### 7. Parar e recomeçar

```
docker compose down          # para tudo; os dados (volumes) ficam
docker compose down -v       # para tudo e APAGA os dados: Kafka, InfluxDB, Grafana, alertas
```

Depois de `down -v` o token que já existe continua a servir: o servidor novo lê `secrets/admin-token.json` no primeiro arranque e adota-o. Basta `docker compose up -d --build` (secção 2).

Para trocar de token, gere-o com `--force` **sempre depois de** `down -v`:

```powershell
# Windows PowerShell
docker run --rm -v "${PWD}:/work" -w /work python:3.12-slim python scripts/make_token.py --force
```
```bash
# macOS / Linux
docker run --rm -v "$PWD:/work" -w /work python:3.12-slim python scripts/make_token.py --force
```

e de novo `docker compose up -d --build`. **Nunca** use `--force` com os volumes ainda a existir: o servidor fica com o token antigo e o `token.env` com o novo, e o `influxdb3-init` falha com `401 Unauthorized` (ver Problemas comuns).

## Problemas comuns

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `port is already allocated` no `up` | Outra aplicação (ou outra cópia do projeto) usa a porta 9094, 8181, 8888 ou 3000 | Pare-a (`docker ps` mostra os contentores a correr) ou faça `docker compose down` na outra pasta |
| O token responde `already exists` | Há um token de uma execução anterior | Ver a secção 1: `--force` só junto com `docker compose down -v` |
| `alarms-init` sai com erro ou `FAILED` no log | Sem internet: não conseguiu descarregar os plugins do GitHub ou os pacotes do PyPI | Ligue-se à internet e corra `docker compose up -d` de novo (o job é idempotente). O resto da plataforma funciona sem alarmes |
| Um job falha com `$'\r': command not found` ou `bad interpreter` | Um `.sh` com fins de linha CRLF (Windows) | Ver "Windows: line endings" |
| `influxdb3-init` sai com `401 Unauthorized`; o Explorer ou o Grafana dão erro de autorização | Token gerado com `--force` sem `down -v`: o servidor continua com o token que adotou no primeiro arranque e o `token.env` tem outro | `docker compose down -v` e `docker compose up -d --build`: o servidor novo adota o token atual |
| Um painel do dashboard diz "No data" | O intervalo de tempo não apanha a bateria | Alargar o intervalo (por exemplo "Last 3 hours") |
| O `verify` falha logo a seguir à bateria | As últimas janelas ainda não fecharam ou não foram escritas | Esperar 1 a 2 minutos e repetir |
| O `verify` falha numa segunda bateria | Há duas baterias na plataforma | Recomeçar do zero (secção 7) |
| Um comando colado não corre, ou corre com argumentos estranhos | Vários comandos colados de uma vez: um `docker compose exec` (por exemplo o reset dos offsets da E3) lê as linhas seguintes como entrada | Colar e correr um comando de cada vez |

### Rede que bloqueia o GitHub ou o PyPI

O `alarms-init` é o único serviço que precisa da internet: o Processing Engine do InfluxDB descarrega os plugins (`gh:influxdata/...`) do GitHub e os pacotes Python do PyPI. Se a rede os bloquear (por exemplo, um proxy), o `alarms-init` sai com `FAILED` no log (`docker compose logs alarms-init`) e os alarmes não ficam criados; **o resto da plataforma arranca e funciona** (tópicos, motor, ingestão, dashboard, `verify` sem A1–A3). As notas da PL07 (tabela de problemas) dizem para verificar a rede e avisar o docente; depois de a rede voltar, `docker compose up -d` repete o job, que é idempotente. As versões dos pacotes e o commit e o sha256 dos plugins que usámos estão em `evidence/D_images.txt`.

## Limitações (o que a plataforma não garante)

1. **Disponibilidade:** o Kafka corre num só nó, sem replicação; um disco perdido perde o log.
2. **Exactly-once:** só o efeito nos resultados é equivalente (D6, D9). Os alarmes não são idempotentes: uma carga repetida ou um replay voltam a alertar (E4).
3. **Leituras muito atrasadas:** uma leitura que chega depois de a sua janela fechar (fim da janela + 20 s) vai para o late e não conta na janela; a watermark confia no relógio dos dispositivos.
4. **`hr_critical`:** conta por atleta *e* fase (D11), e não sabemos o que acontece aos contadores do plugin num reinício do InfluxDB (a E2 não o pôde observar).
5. **Segurança:** o Kafka aceita qualquer cliente em PLAINTEXT, e o token chega aos serviços numa variável de ambiente.
6. **Reprodutibilidade futura:** as imagens são referidas por tag e os plugins `gh:` e os pacotes não têm versão fixa (registámos o que usámos).
7. **Motor que só volta depois do fim da heat:** as mensagens não trazem a hora de entrega, por isso, se o motor recuperar só depois de a bateria acabar, as leituras atrasadas da última janela podem contar como `ok` em vez de `late` (D4). Se voltar durante a bateria, o resultado é o de uma bateria sem crash (E1).
8. **Classificação durante um replay:** depois de um restart, o motor volta a publicar a história do leaderboard, e enquanto isso o Grafana mostra uma classificação antiga. Na E1 durou um instante: o motor novo republicou as primeiras 41 linhas em menos de 1 ms (`evidence/E1.md`).

## Organização do repositório

```
compose.yaml               a plataforma completa (três zonas de rede, serviços, jobs de set-up)
scoring_engine/            o motor: core.py e engine.py (nossos), main.py (fornecido), testes
telegraf/                  ingest.conf (Kafka -> InfluxDB) e edge.conf (métricas do próprio agente -> Kafka)
scripts/setup/setup.sh     jobs idempotentes: base de dados, tabelas e triggers dos alarmes
dashboard/                 nazare.json (o dashboard, provisionado) e queries.sql (o SQL de cada painel)
grafana/provisioning/      data source e provider do dashboard
evidence/                  evidência dos checkpoints e das experiências (E1–E4), com hipóteses e resultados
report/                    relatório (LaTeX)
DECISIONS.md               registo das decisões de desenho, com o porquê de cada uma
simulator/, scripts/verify/, scripts/probe/, scripts/make_token.py, webhook/   fornecidos pela equipa docente
```

O motor também tem testes. Sem Python no anfitrião, num contentor (o comando do enunciado):

```powershell
# Windows PowerShell
docker run --rm -v "${PWD}:/work" -w /work/scoring_engine python:3.11-slim python -m unittest discover -s tests -v
```
```bash
# macOS / Linux
docker run --rm -v "$PWD:/work" -w /work/scoring_engine python:3.11-slim python -m unittest discover -s tests -v
```

Ou com Python 3.11 ou mais recente instalado:

```
cd scoring_engine
python -m unittest discover -s tests -v
python tests/check_other_seeds.py
```

(no Windows, `py` em vez de `python`). Resultado esperado: todos os testes `OK` e `all runs passed`.

### Repetir as experiências

Cada experiência tem um ficheiro curto em `evidence/` (`E1.md` … `E4.md`) com a hipótese (escrita antes de correr), os comandos, as observações e a conclusão. Cada uma precisa de uma plataforma limpa (secção 7).

- **E1** (motor morto a meio de uma bateria), em [`evidence/E1.md`](evidence/E1.md): num terminal, `python evidence/E1/e1_observe.py` (no Windows, `py`); noutro, o simulador com a seed 12. O observador diz quando fazer `docker compose kill scoring-engine` e `docker compose start scoring-engine`, guarda a linha temporal, os offsets e os logs, e no fim pede o `verify`.
- **E2** (InfluxDB parado 60 s), em [`evidence/E2.md`](evidence/E2.md): durante uma bateria, `docker compose stop influxdb3-core`, 60 s depois `docker compose start influxdb3-core`, e no fim o `verify`. O script que fez a linha temporal está em `evidence/E2/e2_run.sh`.
- **E2b** (continuação da E2: o `max_undelivered_messages` visto por dentro do Telegraf), em [`evidence/E2b_max_undelivered.md`](evidence/E2b_max_undelivered.md): a mesma perturbação, com uma configuração **só da experiência** que faz o `telegraf-ingest` registar o seu buffer. Use `-f` com os dois ficheiros em **todos** os comandos `docker compose` dessa corrida:

  ```
  docker compose -f compose.yaml -f evidence/E2b/compose.e2b.yaml up -d --build
  ```
- **E3** (reset dos offsets da telemetria), em [`evidence/E3.md`](evidence/E3.md): depois de uma bateria com o `verify` a passar, `stop` do motor, reset do group para o início e `start`. `python evidence/E3/e3_snapshot.py E3 antes` (e depois `E3 depois`) guarda o estado e diz se o conteúdo é igual. A E3b é o mesmo com a bateria a decorrer.
- **E4** (a mesma bateria publicada duas vezes), em [`evidence/E4.md`](evidence/E4.md): numa plataforma limpa, `bash evidence/E4/e4_run.sh <pasta de saída>` corre as duas cópias com o mesmo `--t0`, tira as fotografias antes e depois da segunda e corre o `verify` nas duas vezes.
