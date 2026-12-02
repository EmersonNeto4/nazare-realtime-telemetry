# CLAUDE.md — Projeto SIC: Nazaré big-wave telemetry

Contexto para o Claude (e para nós) trabalhar neste repositório. Ler antes de qualquer tarefa.

## 1. O projeto

Trabalho prático da cadeira de **Sistemas de Informação na Cloud (SIC)**, LIACD 2026/27, 1.º semestre.
Plataforma de dados em tempo real para uma bateria de surf de ondas gigantes na Nazaré:
simulador → **Kafka** → **scoring engine (nosso)** → Kafka → **Telegraf** → **InfluxDB 3** → alarmes (webhook) + **Grafana**.

- Enunciado: [Assignment_Nazare_Student.md](Assignment_Nazare_Student.md) (PDF em [docs/enunciado.pdf](docs/enunciado.pdf)).
- Guia de validação do professor: [Validation_Guide_Student.md](Validation_Guide_Student.md). É o que a equipa docente faz à nossa entrega.
- **Entrega: 14/12/2026** (zip `SIC_Nazare_<números>.zip` no Inforestudante). **Defesa: 15–16/12/2026**, 15 min por par.
- Material das aulas (referência): `aulas/PL7` (InfluxDB 3, plugins, triggers), `aulas/PL9` (Kafka, Telegraf edge), `aulas/PL6` (TICK). Ver secção "Material das aulas" no fim.

### Equipa e divisão

| | Pessoa | Responsável por |
|---|---|---|
| P1 "Motor" | **Emerson** (GitHub `EmersonNeto4`) | `scoring_engine/core.py`, `engine.py`; Checkpoint B; DDR D3, D4, D5, D6, D12; E1, E3 |
| P2 "Plataforma" | **Gonçalo** (GitHub `bentoagoncalo-lgtm`) | `compose.yaml` (zonas, serviços), `telegraf/*.conf`, `scripts/setup/setup.sh` (alarmes), `dashboard/`; Checkpoints A e D; DDR D1, D2, D7, D8, D9, D10, D11, D13; E2, E4 |
| Juntos | ambos | Checkpoint C, README, validação V1–V9, relatório, ensaio da defesa |

A defesa tem um **multiplicador individual**: os dois têm de perceber **tudo**, sobretudo cada linha de `scoring_engine/main.py`.

## 2. Como trabalhamos com o Claude (OBRIGATÓRIO)

1. **Plano primeiro.** Antes de alterar qualquer ficheiro, o Claude apresenta o plano: o que vai fazer, que ficheiros toca, porquê e como vai verificar. **Só avança depois de aprovação explícita.** Ler ficheiros e correr testes só de leitura não precisa de aprovação.
2. **Executar** o que foi aprovado, sem acrescentar extras. Se surgir algo fora do plano, parar e perguntar.
3. **Explicar no fim**, para que percebamos mesmo: o que mudou, porque funciona, com diagramas ASCII, exemplos concretos (valores, linhas temporais) e a ligação ao conceito da cadeira e à decisão DDR correspondente. O objetivo é sabermos defender sozinhos.
4. **Registar** cada decisão relevante em [DECISIONS.md](DECISIONS.md) e, se for matéria do relatório, acrescentar o rascunho em [report/relatorio.tex](report/relatorio.tex).
5. Respostas e documentos em **português de Portugal**.

## 3. Fluxo Git

```
main  ────────────●─────────────────────────●──────▶  (só versões estáveis: marcos e entrega)
                   \                       /
dev   ──●──────●────●─────●──────●────────●───────▶  (branch por omissão; integração)
         \    /      \   /        \      /
feat/... ●──●         ●─●          ●────●             (uma branch por issue/tarefa)
```

- **Cada tarefa é uma issue** (template [.github/ISSUE_TEMPLATE/tarefa.md](.github/ISSUE_TEMPLATE/tarefa.md)), com etiquetas de quem (`P1-motor`, `P2-plataforma`, `ambos`), de tipo (`feat`, `exp`, `docs`, `test`, `chore`) e de área (`engine`, `plataforma`, `relatorio`), e um milestone semanal: **S1: Bases (29/11)**, **S2: Pipeline completo (06/12)**, **S3: Entrega (13/12)**. As issues #1–#21 cobrem o enunciado todo; a ordem dos números segue as dependências.
- **`dev` é a branch por omissão.** Os PRs vão para `dev`; `Closes #N` no PR fecha a issue quando o PR entra em `dev`.
- **`main`** só recebe `dev` em marcos (Checkpoints, entrega final), também por PR.
- Uma branch por tarefa, criada a partir de `dev` atualizada:
  `feat/…` (funcionalidade), `fix/…` (correção), `docs/…` (relatório, README), `exp/…` (experiências E1–E4), `chore/…` (infraestrutura do repo).
  Exemplo: `feat/leaderboard`, `feat/network-zones`, `exp/e1-kill-engine`.
- Commits no estilo *conventional commits* em português: `feat: watermark com partições idle`, `fix: …`, `docs: …`, `test: …`, `chore: …`.
- **Nunca** fazer push direto para `dev` ou `main`; tudo passa por PR, revisto pelo outro elemento.
- **PRs:** usar o template ([.github/pull_request_template.md](.github/pull_request_template.md)). O resumo é curto, mas tem de ficar claro **o quê, porquê, como se testou e o que o revisor deve olhar**, para que o colega perceba o trabalho sem ter de perguntar.

## 4. Estrutura

```
compose.yaml               stack completa (TODO 1–3: zonas, scoring-engine, telegrafs)
scoring_engine/            core.py + engine.py (NÓS), main.py (fornecido), tests/
telegraf/                  ingest.conf (6 inputs em falta), edge.conf (vazio)
scripts/setup/setup.sh     jobs idempotentes: db e alarms (TODO 5)
dashboard/                 nazare.json (TODO 6, uid nazare-heat) + queries.sql
grafana/provisioning/      datasource e provider (fornecidos)
evidence/                  provas: A_probe.json, E1.md…E4.md, verify, screenshots
report/                    relatorio.tex + refs.bib (só o DDR D1–D13, máx. 4 páginas em PDF; sem capa)
simulator/ scripts/verify/ scripts/probe/ scripts/make_token.py   (fornecidos; NÃO alterar)
```

## 5. Regras do projeto (cada uma vale pontos)

- **Segredos:** nunca commitar `token.env`, `secrets/admin-token.json` nem um token (`apiv3_…`). Nunca guardar a saída de `docker compose config` em `evidence/`. Uma entrega com credencial perde D13.
- **Um só comando:** depois do token, `docker compose up -d --build` tem de levantar tudo (tópicos, BD, tabelas, triggers, dashboard). Nenhum passo manual numa UI.
- **Idempotência:** os jobs `kafka-init`, `influxdb3-init` e `alarms-init` correm em cada `up`; testar sempre dois `up` seguidos.
- **Line endings LF** (`.gitattributes`). Um `.sh` com CRLF falha no contentor com um erro enganador.
- **Versões fixas** (secção 3.1 do enunciado). Não mudar sem razão escrita no relatório.
- **Não alterar** `simulator/`, `scripts/verify/`, `scripts/make_token.py`: a equipa docente substitui-os pelas suas cópias. Também não alterar `scoring_engine/main.py` nem as assinaturas de `core.py`/`engine.py`.
- **Sem hard-coding:** a defesa usa uma seed desconhecida; nada pode depender da seed 2026 (atletas, índices de janela, constantes).
- `compose.yaml` sem `privileged`, `docker.sock`, `network_mode`, `pid:`, `cap_add`, `devices:` nem `../`.

## 6. Comandos (Windows PowerShell, a partir da raiz do repo)

```powershell
# Testes do motor (Parte B), sem Docker
cd scoring_engine; py -m unittest discover -s tests -v; py tests/check_other_seeds.py; cd ..

# Token (único passo antes do up) e arranque
docker run --rm -v "${PWD}:/work" -w /work python:3.12-slim python scripts/make_token.py
docker compose up -d --build
docker compose ps -a

# Probe, heat e verificação
docker compose --profile tools run --rm probe
docker compose --profile run run --rm simulator --seed 2026 --heat-minutes 10 --speedup 4
docker compose --profile tools run --rm verify --seed 2026 --heat-minutes 10

# Recomeçar do zero (apaga volumes; o token atual continua a servir. make_token.py --force só junto com down -v)
docker compose down -v

# Relatório
cd report; latexmk -pdf relatorio.tex; cd ..
```

URLs: Grafana http://localhost:3000 (admin / `nazare-lab`), Explorer http://localhost:8888, InfluxDB http://localhost:8181.

## 7. Checkpoints

| | Passa quando | Evidência |
|---|---|---|
| A | 3 jobs `exited (0)`, probe com `as_designed: true` em todas as linhas | `evidence/A_probe.json` |
| B | testes públicos + `check_other_seeds.py` → `all runs passed` | `evidence/V2_engine.txt` |
| C | `verify`: K1–K4 e I1–I3 `[PASS]` | `evidence/V5_verify_*.txt` |
| D | clean start (`down -v` → token → `up`) com alarmes e dashboard sem intervenção | screenshots, `ps -a` |
| E | E1–E4 com hipótese escrita **antes**, comandos, logs, `verify` | `evidence/E1.md…E4.md` |

## Material das aulas
A pasta aulas/ tem o material das aulas práticas (PL2 Docker, PL3 Build/Compose, PL4 Volumes/Redes, PL6 TICK, PL7 InfluxDB 3, PL9 Kafka). Usa-o como referência de estilo e configuração do professor (Compose, Kafka, Telegraf, InfluxDB, Grafana), mas não é o projeto. O enunciado está em docs/enunciado.pdf.
