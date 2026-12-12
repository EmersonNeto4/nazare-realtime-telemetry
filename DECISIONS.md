# Registo de decisões

Aqui ficam **todas** as decisões que tomamos ao longo do projeto, por ordem cronológica: técnicas, de organização e de relatório.
Quando uma decisão alimenta uma entrada do Design Decision Register do relatório (D1–D13), indica-se na coluna **DDR**. Assim, ao escrever o relatório, basta procurar aqui.

**Regras**
- Uma entrada por decisão. Não se apaga: se mudarmos de ideias, cria-se uma nova entrada que **substitui** a antiga ("Substitui #N") e marca-se a antiga como `~~substituída~~`.
- "Evidência" aponta para um ficheiro em `evidence/`, um teste, um PR ou um commit.

## Modelo

```markdown
### #N — Título curto
- **Data:** AAAA-MM-DD · **Quem:** Emerson | Gonçalo | ambos · **DDR:** Dx | — · **PR/Issue:** #
- **Decisão:** o que escolhemos.
- **Alternativas:** o que considerámos e não escolhemos.
- **Porquê:** a razão (com fonte, se for DDR).
- **Evidência:** como sabemos que funciona.
```

---

## Decisões

### #1 — Organização do repositório
- **Data:** 2026-11-23 · **Quem:** ambos · **DDR:** — · **PR/Issue:** —
- **Decisão:** repositório GitHub privado `sic-nazare`. O conteúdo de `student/` fica na raiz do repo, porque o zip de entrega exige `compose.yaml` na raiz. O primeiro commit tem o código inicial exatamente como foi fornecido.
- **Alternativas:** manter a pasta `student/` (obrigava a reorganizar tudo no momento de fazer o zip); repositório público (outros grupos poderiam copiar).
- **Porquê:** a estrutura do repo coincide com a da entrega, e `git diff 6a1b9dd` mostra sempre tudo o que alterámos em relação ao enunciado.
- **Evidência:** commit `6a1b9dd`.

### #2 — Fluxo de trabalho Git
- **Data:** 2026-11-23 · **Quem:** ambos · **DDR:** — · **PR/Issue:** —
- **Decisão:** `dev` é a branch por omissão; uma branch por tarefa (`feat/`, `fix/`, `docs/`, `exp/`, `chore/`); tudo entra em `dev` por PR revisto pelo outro elemento, com `Closes #N` para fechar a issue. `main` só recebe `dev` nos marcos.
- **Alternativas:** trabalhar só em `main`; `main` como branch por omissão (as issues só fechariam no fim).
- **Porquê:** cada um vê e percebe o trabalho do outro através do PR, o que é essencial para a defesa individual. As issues fecham quando o trabalho é integrado.
- **Evidência:** configuração do repositório no GitHub.

### #3 — Divisão de tarefas
- **Data:** 2026-11-23 · **Quem:** ambos · **DDR:** — · **PR/Issue:** —
- **Decisão:** Emerson = P1 "Motor" (Parte B, D3/D4/D5/D6/D12, E1/E3); Gonçalo = P2 "Plataforma" (Partes A e D, D1/D2/D7/D8/D9/D10/D11/D13, E2/E4); juntos: Parte C, README, validação, relatório.
- **Alternativas:** dividir por DDR em vez de por componente; os dois a trabalhar em tudo.
- **Porquê:** as partes A/D e B são quase independentes até à Parte C e podem avançar em paralelo. Cada um escreve a entrada DDR do que implementa.
- **Evidência:** —

### #4 — Relatório em LaTeX, em português, escrito durante o projeto
- **Data:** 2026-11-23 · **Quem:** ambos · **DDR:** — · **PR/Issue:** —
- **Decisão:** `report/relatorio.tex` + `report/refs.bib`, em português. Cada entrada DDR é escrita por quem implementa a parte, no mesmo PR ou logo a seguir.
- **Alternativas:** Word/Google Docs; escrever tudo na última semana.
- **Porquê:** com 3 semanas não há tempo para escrever o relatório no fim. O LaTeX fica versionado com o código e entra na revisão por PR.
- **Evidência:** —

### #5 — Planeamento com issues, etiquetas e milestones semanais
- **Data:** 2026-11-23 · **Quem:** ambos · **DDR:** — · **PR/Issue:** #1–#21, #22
- **Decisão:** 21 issues que cobrem todo o enunciado, numeradas pela ordem das dependências (p.ex. #9 Checkpoint C antes de #10 Dashboard, que precisa de dados). Três milestones: S1 (29/11), S2 (06/12), S3 (13/12). As entradas DDR não têm issue própria: são uma alínea da issue da funcionalidade correspondente. Template de issue em `.github/ISSUE_TEMPLATE/tarefa.md`.
- **Alternativas:** um quadro (GitHub Projects); poucas issues grandes por parte (A–F).
- **Porquê:** issues pequenas cabem num PR revisível; os milestones mostram o progresso de cada semana; o relatório avança ao mesmo ritmo que o código.
- **Evidência:** separador Issues/Milestones do GitHub.

### #6 — Leaderboard: merge pelo máximo de (rev, score_x10, valid)
- **Data:** 2026-11-25 · **Quem:** Emerson · **DDR:** D5 · **PR/Issue:** #1
- **Decisão:** para cada `ride_id` guarda-se só a maior versão segundo a ordem `(rev, score_x10, valid)`. O `rev` decide; `score_x10` e `valid` só desempatam duas mensagens diferentes com o mesmo `rev`, para que até esse caso anómalo dê o mesmo resultado em qualquer ordem. O `event_ts_ms` não é usado. `apply_score` devolve `True` só se a versão guardada mudou. Um atleta que aparece numa nota sem ter sido registado é acrescentado à classificação.
- **Alternativas:** última mensagem a chegar ganha; last-write-wins pelo `ts`; guardar todas as revisões; ignorar o empate no mesmo `rev` (ficaria a primeira a chegar, dependente da ordem).
- **Porquê:** o máximo é comutativo, associativo e idempotente, o que torna o resultado independente da ordem, dos lotes e dos duplicados ou replays (Shapiro et al. 2011). O `ts` é igual em todas as revisões de uma onda, por isso não serve para as ordenar.
- **Evidência:** 7 testes públicos + 4 em `tests/test_leaderboard_extra.py`; 10 seeds × 20 ordens aleatórias iguais à referência do simulador.

### #7 — WindowAggregator: relógio, veredictos, janelas vazias e aritmética inteira
- **Data:** 2026-11-27 · **Quem:** Emerson · **DDR:** D3, D11, D12 · **PR/Issue:** #2
- **Decisão:**
  1. `add()` **não** mexe na watermark; só `advance_watermark()` a move, e nunca para trás. O relógio é do engine (mínimo entre partições, #3).
  2. Ordem dos veredictos: `dup` (slot já contado, em janela aberta ou fechada) → `late` (janela fechada ou fechável) → `ok`.
  3. Janelas vazias: grelha `[empty_from, empty_until)`. O `empty_from` (início da heat) é dado pelo engine; se faltar, usa-se a primeira janela vista. Cada atleta de `expected` sem dados numa janela fechável recebe `count = 0`, e a janela fica no registo com máscara 0, para não ser emitida duas vezes.
  4. Estatísticas em inteiros (escalas 100/10/100, com `round`); a média faz uma só divisão no fim.
  5. Numa janela vazia, `speed_mean`, `speed_max`, `hr_mean`, `hr_max` e `accel_max` são `null`. **A combinar com o Gonçalo (#6):** estes campos têm de ter `optional = true` no `ingest.conf`. Se o Telegraf não aceitar `null`, o engine (#3) omite-os ao publicar.
- **Alternativas:** `add()` avançar a watermark para o maior `ts` (o docstring original sugere-o); `late` antes de `dup`; gerar vazias só para janelas onde outro atleta teve dados; `0` nas estatísticas das vazias; somar `float`.
- **Porquê:** (1) com a watermark pelo máximo, uma partição adiantada fecharia janelas de outras partições ainda atrasadas (D4). (2) Um duplicado de uma leitura contada não pode também ir para o side output (K4). (3) O alarme `signal_lost` precisa de uma linha quando não chegam dados (D11). (4) A soma de `float` depende da ordem (D12). (5) `null` é a verdade ("sem dados"); `0` faria o batimento cair para 0 no Grafana.
- **Evidência:** 4 testes públicos + 7 em `tests/test_window_extra.py`; com relógio ideal, 7 seeds (7 e 10 min) iguais ao oráculo do simulador (contagens, atrasados, conservação, vazias só para o atleta silencioso).
- **Atualização (2026-11-28, #13):** o ponto 5 ficou resolvido no #30. O `json_v2` do Telegraf 1.40 ignora os campos a `null` e escreve só `count = 0`, por isso o engine publica as janelas vazias tal como saem do `core.py` e não é preciso `optional = true`.

### #8 — Três zonas de rede no compose (field, stream, storage)
- **Data:** 2026-11-28 · **Quem:** Gonçalo · **DDR:** D8 · **PR/Issue:** #4
- **Decisão:** três redes `bridge` com nome fixo (`nazare-field`, `nazare-stream`, `nazare-storage`). Zonas por serviço:
  - `field`: kafka, simulator, probe;
  - `stream`: kafka, kafka-init, scoring-engine, telegraf-edge, telegraf-ingest, verify;
  - `storage`: influxdb3-core, influxdb3-explorer, grafana, webhook, influxdb3-init, alarms-init, telegraf-ingest, verify.

  Os únicos serviços da plataforma que fazem de ponte são o `kafka` (field–stream) e o `telegraf-ingest` (stream–storage). O `verify` também liga `stream` e `storage`, mas é um job de verificação de confiança (perfil `tools`) e nunca entra na `field`. A `field` é `internal: true` (sem saída para fora); `stream` e `storage` são normais.
- **Alternativas:** rede única (código inicial); uma rede por par de serviços; as três zonas `internal`; `verify` em field + storage; `kafka-init` em field.
- **Porquê:** um contentor só resolve e alcança serviços com quem partilha uma rede, por isso a rede é a fronteira de confiança (segmentação *zero trust*, Rose et al. 2020, NIST SP 800-207). A `storage` não pode ser interna, porque o `influxdb3-core` descarrega plugins e pacotes da internet e porque o Docker não publica portas (Grafana 3000, Explorer 8888) de serviços que só estão em redes internas. Pela mesma razão a `stream` também não pode ser interna: o `kafka` publica a porta 9094 para o anfitrião e, com a `field` interna, a `stream` é a sua única rede não interna (se fossem as duas internas, o Docker não publicava a 9094). É a resposta a "porque não as três internas?". O `verify` em field ligaria a zona dos produtores à storage. O `kafka-init` é um job de confiança e só precisa do broker.
- **Evidência (2026-11-28):**
  - probe com 7/7 linhas `as_designed: true` (só `kafka:9092` responde; os outros nomes dão `name-not-resolved`);
  - um contentor em `nazare-field` não chega a `1.1.1.1:443`; em `stream` e `storage` chega;
  - as portas 9094, 8181, 8888 e 3000 continuam abertas no anfitrião;
  - o simulador (seed 2026, 5 min) publicou as 4832 mensagens a partir da field;
  - dois `up` seguidos: os três jobs `exited (0)`.

  `evidence/A_probe.json` guardado na #7 (2026-11-28, plataforma limpa, depois de dois `up`). **É provisório para o `scoring-engine` (revisão do #29):** o DNS do Docker só resolve contentores a correr, e o motor estava em `Restarting` (sem `engine.py`); da própria stream, `scoring-engine` também dava `name-not-resolved`. Prova provisória: um substituto com o alias `scoring-engine` na stream (`python -m http.server 9999`) resolve e aceita ligação a partir da stream, dá `name-not-resolved` a partir da field, e o probe marca-o `as_designed: true`. Depois da #3, com o motor `Up`, voltar a gerar o `A_probe.json` e guardar a resolução a partir da stream. O `V3_ps.txt` fica para a mesma altura.
- **Atualização (2026-11-30, #33): evidência definitiva**, depois do #32. Numa plataforma limpa (`down -v`, token novo, dois `up`), com os 8 serviços `running` e `RestartCount=0` em todos:
  - `evidence/V3_ps.txt`: as duas saídas do `ps -a` (3 jobs `Exited (0)` nas duas vezes);
  - `evidence/A_probe.json`: 7/7 `as_designed: true`, com o motor a correr (igual byte a byte ao provisório: o probe só vê a field, onde o motor dá `name-not-resolved` esteja em baixo ou isolado);
  - `evidence/A_dns.txt`: resolução por zona, que é o que distingue "isolado" de "em baixo". Da field só o `kafka`; da stream o `scoring-engine`, o `kafka` e o `telegraf-ingest`; da storage o `telegraf-ingest`, o `influxdb3-core`, o `grafana` e o `webhook`.

### #9 — Serviços scoring-engine, telegraf-ingest e telegraf-edge; política de restart
- **Data:** 2026-11-28 · **Quem:** Gonçalo · **DDR:** D13 (e D8, D6) · **PR/Issue:** #5
- **Decisão:**
  - `scoring-engine`: `build: ./scoring_engine`, imagem `nazare-scoring-engine:1.0`, `container_name` fixo, zona stream, arranca depois do `kafka-init`.
  - `telegraf-ingest`: `telegraf:1.40`, zonas stream + storage, `env_file: token.env`, arranca depois do `kafka-init` **e** do `influxdb3-init` (`service_completed_successfully`). Sem `container_name`, como na PL09, para poder ser escalado.
  - `telegraf-edge`: `telegraf:1.40`, zona stream, sem token, sem `container_name` (coerente com o ingest).
  - Os três com `restart: unless-stopped`.
- **Alternativas:** `restart: on-failure` ou `no` no motor; `telegraf-ingest` dependente só de `influxdb3-core: service_healthy` (como na PL09); dar o token ao edge.
- **Porquê:** o `main.py` termina de propósito quando um envio falha ("the supervisor restarts us") e precisa de quem o reinicie; o replay é inofensivo (D6). `unless-stopped` é coerente com os outros serviços. Esperar pelo `influxdb3-init` garante que a base de dados e as tabelas dos alarmes existem antes da primeira escrita (exigido no enunciado, Parte A.2). O edge não conhece o InfluxDB, por isso não recebe credenciais (privilégio mínimo).
- **`container_name` fixo no motor (revisão do #28):** é a resposta à pergunta do guia "What happens if two engines run in the same consumer group?". O `main.py` usa `consumer.assign(...)` e não `subscribe(...)`; com `assign` o Kafka **não reparte** as partições pelos membros do grupo. Dois motores leriam ambos todas as partições, publicariam tudo a dobrar e sobrescreveriam os commits um do outro. Com o nome fixo, o Compose recusa escalar o serviço (`--scale scoring-engine=2` → aviso "custom container name … Remove the custom name to scale the service", fica um só contentor).
- **Sem `container_name` no edge (revisão do #28):** o nome do contentor não muda o `hostname` (continua a ser o ID do contentor), por isso não dava um `host` estável. O `host` estável vem de `hostname = "telegraf-edge"` no `edge.conf` (#7, decisão #10).
- **Observação (importante para a E1, #13):** `unless-stopped` reinicia após uma falha do processo (o motor, ainda sem `engine.py`, fica em `Restarting (1)`), mas **não** após `docker compose kill`, que o Docker trata como paragem manual: o contentor fica `exited (137)`. Na E1 é preciso `docker compose start scoring-engine`.
- **Evidência (2026-11-28):**
  - dois `up` seguidos: os três jobs `exited (0)`; `telegraf-ingest` `Up`;
  - probe 7/7 `as_designed: true`; da field, `telegraf-ingest` e `influxdb3-core` não se resolvem; da stream, `telegraf-ingest` sim e `influxdb3-core` não; da storage, `telegraf-ingest` sim e `kafka` não;
  - simulador (seed 2026, 5 min): 4710 linhas em `athlete_telemetry` (= leituras únicas; os 9 duplicados sobrescreveram-se) e 81 em `buoy_conditions`;
  - `kill` + `start` do ingest: 4710 linhas antes e depois, lag 0.

### #10 — telegraf-edge: métricas próprias para o Kafka (versão, chave, acks)
- **Data:** 2026-11-28 · **Quem:** Gonçalo · **DDR:** D6 (parágrafo do edge, P2), D8 · **PR/Issue:** #7
- **Decisão:** `telegraf/edge.conf` com `[[inputs.internal]]` (com `collect_memstats`) → `[[outputs.kafka]]`:
  - `brokers = ["kafka:9092"]`, `topic = "nazare.platform.metrics"`, `data_format = "influx"`;
  - `version = "2.8.0"`;
  - `routing_tag = "host"` com `hostname = "telegraf-edge"` no `[agent]`;
  - `required_acks = -1`, `max_retry = 3`;
  - `interval` e `flush_interval` de 10 s, `metric_buffer_limit = 10000`.
- **Alternativas:**
  - `required_acks = 0` (sem confirmação) ou `1` (só o líder);
  - `routing_key = "random"` ou sem chave;
  - `version` vazio;
  - deixar o `host` com o id do contentor.
- **Porquê:**
  - **acks:** `-1` só confirma quando todas as réplicas em sincronia têm a mensagem. Com um só broker é igual a `1`, mas o significado mantém-se se o cluster crescer. Uma escrita sem confirmação volta a ser tentada (o buffer guarda-a), por isso o edge é *at-least-once*. Um duplicado tem o mesmo measurement + tags + timestamp e sobrescreve-se no InfluxDB (D6, D9). `0` perderia métricas em silêncio quando o broker falha.
  - **Chave:** o enunciado fixa a chave do tópico em `host` (secção 4.2, tabela dos tópicos produzidos). Fixar o `hostname` dá uma chave estável entre recriações do contentor; o id do contentor mudaria em cada `up --force-recreate`.
  - **Versão:** a versão mínima do protocolo que o cliente (sarama) assume, igual à da PL09. Fica explícita porque o Kafka 4.0 deixou de aceitar versões do protocolo anteriores à 2.1 (KIP-896).
  - **Fronteira:** o edge não tem token nem URL do InfluxDB e só está na zona stream (D8).
- **Evidência (2026-11-28):**
  - `telegraf-edge` `Up`, `RestartCount=0`, nenhum `E!` desde a nova configuração (antes: 120 × `no outputs found`);
  - as 3 primeiras mensagens do tópico (`kafka-console-consumer --max-messages 3`) são `internal_agent`, `internal_gather` e `internal_serializer`; uma leitura completa do tópico mostra também `internal_write` (e `internal_memstats`), todas com chave `telegraf-edge`;
  - `internal_write`: `metrics_written=20`, `write_errors=0`, `metrics_dropped=0`;
  - dois `up` seguidos: os três jobs `Exited (0)`; probe 7/7 `as_designed: true`.

  As tabelas `internal_*` no InfluxDB (V6.3) dependem do input `platform.metrics` do `ingest.conf` e são verificadas na #6.

### #11 — telegraf-ingest: os 5 inputs em falta (contrato 4.4), consumer groups e `max_undelivered_messages`
- **Data:** 2026-11-28 · **Quem:** Gonçalo · **DDR:** D9, D10 · **PR/Issue:** #6
- **Decisão:** um `[[inputs.kafka_consumer]]` por tópico, cada um com o seu `consumer_group` (`nazare-ingest-<alias>`), `offset = "oldest"`, `kafka_version = "2.8.0"`:

  | Input | Tópico → measurement | Timestamp | `max_undelivered_messages` |
  |---|---|---|---|
  | ride | ride.events → `ride_score` | `ts` | 200 |
  | window | metrics.window → `athlete_window` | `window_start` | 1000 |
  | late | telemetry.late → `late_event` | `ts` | 500 |
  | leaderboard | leaderboard → `leaderboard` (`rename` rank → pos) | chegada | 200 |
  | platform | platform.metrics → `internal_*` (`data_format = "influx"`) | o do edge | 500 |

  Tags e fields exatamente os do contrato. Ficam de fora `event` e `heat_id` (ride), `window_end` e `mask` (janelas) e o tópico `nazare.heat.control`, que não está no contrato.
- **Ambiguidade resolvida com o Gonçalo:** o enunciado diz "six more inputs", mas o contrato tem 7 fontes, 2 já no código inicial. Interpretação: 5 inputs novos (= 6 measurements + platform metrics), coerente com V6.3 ("six measurements of section 4.4"). **Revisão do #30:** o comentário do código inicial no `compose.yaml` ("consumes the eight topics") também aponta para 8 (2 + 6), o que incluiria o `nazare.heat.control`. Mantemos 7: o `heat.control` não tem measurement no contrato 4.4, nenhum painel, alarme ou verificação o usa, e criar uma measurement seria inventar um requisito. O comentário passou a "seven topics". Se a equipa docente esclarecer o contrário, é um input a mais.
- **Alternativas:** um único consumer group para todos os inputs; guardar todos os campos da mensagem; timestamp de chegada nas janelas; `timestamp_path` no leaderboard.
- **Porquê:**
  - **Um group por input:** dois inputs num group dividiriam entre si as partições dos dois tópicos a cada rebalance. Cada parser receberia mensagens de um tópico que não espera (ou nenhuma), e os offsets de um tópico seriam confirmados por quem não os escreveu.
  - **Timestamps:** o timestamp do evento faz de um duplicado ou de um replay o mesmo ponto (measurement + tags + timestamp), que se sobrescreve. A janela usa `window_start`, por isso há um ponto por atleta e janela. O leaderboard não tem hora de evento: é o estado atual, e a hora de chegada faz da última linha por atleta a classificação atual (I3).
  - **`max_undelivered_messages`:** limita o que um input tem lido mas ainda não escrito. Com o InfluxDB em baixo (E2), o input pára nesse limite e o Kafka guarda o resto. Os valores acompanham o volume de cada tópico (telemetria 2000 > janelas 1000 > late/platform 500 > ride/leaderboard 200). A soma (4900) fica muito abaixo do `metric_buffer_limit` (50000), por isso o buffer do agente nunca enche nem descarta métricas.
- **Observações:**
  - **Revisões de `ride_score`:** têm as mesmas tags e o mesmo `ts`, por isso fica a última que **chega**, que não é necessariamente a de `rev` maior. Na seed 2026, `a06-R2` chegou com rev 2 e depois com rev 1, e o InfluxDB ficou com rev 1 (score 39 em vez de 27). Responde à pergunta da secção 10 do enunciado. Segue-se o contrato e documenta-se em D9; a classificação correta vem do merge do motor pelo `(rev, …)` (D5). (Não serve consultar `MAX(rev)`: a revisão sobrescrita já não existe no InfluxDB; revisão do #30.)
  - **Leaderboard sem idempotência (revisão do #30):** com a hora de chegada, um replay do motor (E1) ou uma reentrega do Telegraf (E2) cria linhas a mais. É inofensivo porque só conta a última linha por atleta e o tópico tem 1 partição: a ordem é preservada e a última linha escrita é sempre o estado final. **Mas não é instantâneo (revisão do #32, #33):** depois de um restart, o motor relê as notas e o controlo desde o início (`main.py`, linha 126) e volta a publicar a história toda do leaderboard (o `heat_start` com todos a 0 e depois nota a nota). Enquanto o replay dura, a última linha por atleta no InfluxDB, e o painel do Grafana, mostra uma classificação antiga. O estado final fica certo (K1, I3). Hipótese a confirmar na E1 (#13).
  - **Janelas vazias:** os stats `null` são ignorados pelo `json_v2` (sem erro); a linha fica só com `count=0`.
- **Evidência (2026-11-28):**
  - `Loaded inputs: kafka_consumer (7x)`, 7 consumer groups `nazare-ingest-*`, nenhum `E!`; dois `up` seguidos: os três jobs `Exited (0)`;
  - simulador (seed 2026, 5 min): `athlete_telemetry` = 4710; `ride_score` = 24 linhas para 30 mensagens (24 pares `(ride_id, ts)`); tipos Int64/Utf8/Float64 conforme o contrato;
  - `SHOW TABLES`: 5 tabelas `internal_*` (V6.3);
  - mensagens sintéticas (heat `HTEST`): janela cheia + vazia → 2 linhas (a vazia só com `count`); late duplicado → 1 linha; duas atualizações do leaderboard → 2 linhas com timestamps em ns (41 µs de diferença), a última com `pos=1`.
- **Atualização (2026-12-02, revisão do #45): o porquê de um group por input estava errado.** Num group partilhado, cada input só recebe partições dos tópicos que subscreve, por isso nunca receberia mensagens de um tópico que não espera. O problema real é outro: os inputs ficam acoplados (a entrada, saída ou falha de um provoca um rebalance que para todos), e dois inputs do mesmo tópico dividiriam as partições, ficando cada um só com parte dos dados. Corrigidos também o D10 e o comentário do `ingest.conf`.
- **Atualização (2026-12-02):** o professor confirmou que são só 5 inputs novos (7 no total). O "six more inputs" do enunciado é um lapso, e o `nazare.heat.control` não é ingerido no InfluxDB.

### #12 — Alarmes: três triggers data-write do threshold_deadman_checks
- **Data:** 2026-11-28 · **Quem:** Gonçalo · **DDR:** D11 (e D13) · **PR/Issue:** #8
- **Decisão:** em `do_alarms` (`scripts/setup/setup.sh`), depois do `notifier`, uma função `threshold` cria três triggers com os nomes do enunciado:

  | Trigger | Spec | Condição | `trigger_count` | Severidade |
  |---|---|---|---|---|
  | `hr_critical` | `table:athlete_telemetry` | `hr_bpm>185` | 10 | CRITICAL |
  | `signal_lost` | `table:athlete_window` | `count<20` | 1 | ERROR |
  | `hs_advisory` | `table:buoy_conditions` | `hs_m>8` | 3 | WARN |

  `senders=http`, `http_webhook_url=$WEBHOOK`. O `notification_text` é próprio, em português sem acentos e sem vírgulas (a vírgula separa os argumentos), com `$level`, o nome do alarme, `$actual` e `$row` (identifica o atleta ou a boia).
- **Alternativas:** `signal_lost` como deadman check agendado; `trigger_count=1` em todos; severidades iguais; textos por omissão do plugin; textos em inglês ou com acentos.
- **Porquê:**
  - **Severidades:** CRITICAL é risco imediato de vida (queda longa com FC > 185); ERROR é não se saber o estado de um atleta (pode estar debaixo de água ou ser avaria); WARN é um aviso sobre o mar, sem pessoa envolvida.
  - **Janela vazia em vez de deadman:** um trigger de escrita não corre sem escritas, e o deadman do plugin é por tabela e não por atleta, por isso nunca deteta um atleta calado enquanto os outros enviam. A janela com `count=0` do motor transforma a ausência numa escrita.
  - **Textos:** o texto por omissão não diz que alarme é; `$row` traz o atleta, que é o que a equipa de segurança e o `verify` (A1, A2) procuram.
- **Comportamento observado do plugin (para a defesa):**
  - Conta violações consecutivas por `medição:campo:nível:<todas as tags>`; um valor que não viola põe o contador a 0.
  - Ao chegar a `trigger_count` envia o alerta e o contador volta a 0, por isso uma violação longa repete o alerta.
  - "Consecutivas" é pela ordem de escrita; um duplicado ou um replay volta a contar.
  - A tag `phase` faz parte da chave: a contagem da FC é por atleta e fase.
  - O payload no webhook é `{"message": "<texto>"}`. O plugin envia `notification_text` ao `notifier` (`/api/v3/engine/notify`, com o token) e este faz o POST ao webhook. O `$row` identifica o atleta, mas é pouco legível.
  - Os contadores vivem na cache do Processing Engine, em memória do `influxdb3-core`. Hipótese a confirmar na E2 (#15): ao reiniciar o InfluxDB, uma sequência a meio volta a 0.
- **Desvio à especificação no `hr_critical` (revisão do #31):** o enunciado pede "ten consecutive readings of one athlete", e o plugin conta por atleta **e fase**. Uma sequência que atravesse uma mudança de fase (por exemplo 6 em `ride` + 6 em `wipeout`) recomeça e não alerta. A `phase` está no contrato e não pode sair. Para ver o impacto, emulámos o contador do plugin, pela ordem de chegada do simulador, em 402 cenários (seeds 1–200 e 2026, com 5 e 10 min):
  - o caso de atravessar uma fase nunca ocorre no simulador: a FC máxima fora da queda severa é 169,7 em `ride`, 138,6 em `tow`, 108,3 em `waiting` e 182 numa queda normal;
  - contando por fase (o plugin), o atleta `severe` recebe sempre alerta, e não há falsos positivos;
  - contando só por atleta (a letra do enunciado), há menos alertas em 78 cenários e nenhum em 2. Na seed 2, três leituras atrasadas da fase `ride` (FC 155–163) chegam a meio da queda e põem o contador a 0. Com a fase na chave, essas leituras vão para outro contador.

  Conclusão: é um desvio e fica descrito em D11 e nas Limitações. Na prática, a tag protege o contador das leituras atrasadas, porque o plugin conta pela ordem de chegada e não pelo tempo do evento.
- **Latência do `signal_lost` (revisão do #31):** o alerta chega quando a marca de água passa o fim da primeira janela com menos de 20 leituras, mais 20 s. Se o silêncio começa nos primeiros 10 s de uma janela, chega 40–50 s depois; se começa mais tarde, a janela já tem 20 leituras e só a seguinte dispara, até 70 s depois (80 s a contar do início da janela). Somam-se o atraso da marca de água e o flush do Telegraf (2 s). No simulador, o silêncio está alinhado com a grelha, por isso são 50 s.
- **Limitação:** `run` trata "already exists" como sucesso. Se se mudarem os argumentos de um trigger, o antigo mantém-se até um `docker compose down -v` (ou um `delete trigger`).
- **Evidência (2026-11-28):**
  - `alarms-init` duas vezes: 4 × `exists`, `exited (0)`, nenhum `FAILED`; os 4 triggers em `system.processing_engine_triggers`, `disabled=false`;
  - simulador seed 2026, 5 min: 2 × `hr_critical` para `a01` (= `hr_sustained` esperado pelo cenário; `phase=wipeout`) e 2 × `hs_advisory` para `b01` (7 leituras seguidas > 8 m);
  - `signal_lost` com janelas sintéticas: `count=0` → 1 alerta ERROR; `count=58` → nenhum. Log do plugin: `Alert sent to notification plugin with results: {'http': True}`.

  `evidence/V6_webhook.txt` fica para quando o motor produzir janelas reais (#9, #11).

### #13 — Engine: relógio pelo mínimo, idle, `heat_id` e saídas
- **Data:** 2026-11-28 · **Quem:** Emerson · **DDR:** D4, D6 · **PR/Issue:** #3
- **Decisão:**
  1. Relógio: por cada partição registada com `add_source` (4 de telemetria + boia) guarda-se o maior `ts`. A watermark é o mínimo sobre as partições que não estão idle e nunca recua (o `advance_watermark` ignora valores mais baixos).
  2. **Uma partição ativa ainda sem leituras segura o relógio** (o mínimo não é calculado só com as outras).
  3. Todas as partições idle → o relógio fica onde está.
  4. Só a telemetria e a boia atualizam o relógio. Notas e controlo não, mesmo trazendo `ts`.
  5. Em `handle`: relógio → `add` → `_advance()` no fim, para todos os tipos. Uma leitura nunca fica `late` pelo seu próprio avanço, porque a sua janela só fecha a `ws + 50 s` e o `ts` dela é menor do que isso.
  6. `heat_id`: o do `heat_start`. Até ele chegar, usa-se o da primeira mensagem que o traga, porque nos testes a telemetria e as notas podem chegar antes do controlo. Vai nas três saídas, incluindo as janelas vazias.
  7. Leaderboard: guarda-se a última classificação publicada e publica-se só o `diff`, também no `heat_start` (os atletas registados aparecem com 0). `ride_applied` / `ride_ignored` contam se a mensagem mudou o estado, não se a onda é `void`.
  8. Uma só heat por plataforma, como diz o Validation Guide ("one heat per platform"). Não há lógica para várias heats.
- **Alternativas:** relógio pelo máximo; ignorar partições sem leituras; contar o controlo e as notas como relógio; uma watermark por atleta; publicar a classificação inteira a cada nota.
- **Porquê:** (1, 2) no catch-up depois de um restart, uma partição adiantada, ou o mínimo calculado sem uma partição que ainda tem atraso, fecharia janelas cujas leituras ainda não foram lidas (D4). (4) O controlo só tem uma mensagem e nunca é marcado idle (o `main.py` só chama `set_idle` para as partições do relógio), por isso prenderia a watermark no início da heat para sempre. (7) O enunciado pede "one message per athlete whose standing changed", e a measurement `leaderboard` é a única sem idempotência (D9).
- **Evidência:** 8 testes em `tests/test_engine_extra.py`; 32/32 testes e `check_other_seeds` com `all runs passed` (seeds por omissão e 3, 18, 1234, 555, 9) em Python 3.11, em `evidence/V2_engine.txt`. **Teste de mutação:** ignorar as partições sem leituras (2) faz falhar o `test_crash_and_replay` público, porque se perdem janelas. Plataforma real, seed 2026, 10 min: `ok` 9462 + `late` 48 = 9510 leituras únicas, `dup` 17, 160 janelas (8 × 20), uma só vazia (`a04`), 0 janelas abertas no fim.
- **Atualização (2026-12-02): recuperação depois de um crash.** Um ensaio da E1 (seed 5, motor morto 58 s) deu K2 e K3 `[FAIL]`: 15 `late` em vez de 24. Nada se perdeu nem contou a dobrar (4310 + 5185 = 9495), mas 9 leituras que deviam ser `late` contaram como `ok`.
  - **Causa:** depois do restart, o `kafka-python` entrega o atraso uma partição de cada vez. As que ainda não foram lidas seguram o mínimo, e uma leitura atrasada da primeira encontra a janela ainda aberta. O ponto 2 impede fechar janelas cedo demais, mas não impede que fiquem abertas tempo demais. O harness público não o apanha, porque limita o afastamento entre partições a 60 s.
  - **Decisão (a):** uma partição de telemetria que se adiante mais de 5 s (`MAX_DRIFT_MS`) à partição ativa mais atrasada espera. As leituras ficam numa fila por partição e são tratadas pela ordem do relógio. A boia não espera: só move o relógio, e o mínimo ignora quem vai à frente.
  - **Decisão (b):** o commit também não passa da primeira leitura em espera, porque a fila só existe em memória.
  - **Decisão (c), substitui o ponto 3:** com todas as partições idle, o relógio vai até ao maior `ts` visto, em vez de ficar onde está. Se a boia ficasse idle antes da telemetria, a última janela da heat nunca fechava.
  - **Porquê 5 s:** é o período da boia, por isso em funcionamento normal quase ninguém espera. Em 300 seeds, um `late` está sempre a pelo menos 10,1 s do fecho da sua janela, o que deixa folga.
  - **Alternativas:** deixar como estava (o resultado passava a depender do tempo em que o motor esteve morto); ler menos mensagens por `poll` ou pausar partições (era preciso mudar o `main.py`); usar a hora de entrega do Kafka (o `handle` não a recebe).
  - **Limite que fica:** se o motor só voltar depois do fim da heat (a partir dos 620 s de evento), as leituras atrasadas da última janela podem contar como `ok`. Sem telemetria a seguir, nada na mensagem diz a que horas foi entregue.
  - **Evidência:** `tests/test_catch_up.py` (7 testes; o de ponta a ponta falha com o motor antigo nas 3 seeds e passa com o novo, também com um segundo crash a meio da recuperação); 39/39 testes e `check_other_seeds` em `evidence/V2_engine.txt`. Na plataforma, `verify` com tudo `[PASS]`: seed 5 com o motor morto 54 s (24 `late` em 24) e seed 2026 sem crash (52 em 52).
  - **Correção:** os 48 `late` da evidência acima não são a referência da seed 2026, que é 52. Essa corrida usou `--speedup 20`, em que a margem de 5 s do simulador são só 0,25 s reais, e não teria passado o K3. Com `--speedup 4`, o valor do enunciado, dá 52.

### #14 — Dashboard "Nazare heat - live" como ficheiro (4 painéis, variável do atleta, intervalo até now+10m)
- **Data:** 2026-11-30 · **Quem:** Gonçalo · **DDR:** D13 (e D9, D11) · **PR/Issue:** #10
- **Decisão:** `dashboard/nazare.json` (uid `nazare-heat`, refresh 5 s), escrito no formato de exportação do Grafana, com o data source pelo uid fixo `nazare-influxdb` em cada painel e em cada query. O SQL fica também em `dashboard/queries.sql`, com uma versão sem macros para o Explorer.

  | Painel | Tipo | Query | Filtro de tempo |
  |---|---|---|---|
  | Leaderboard atual | tabela | última linha por atleta (`ROW_NUMBER() OVER (PARTITION BY athlete_id ORDER BY time DESC) = 1`), por `pos`, pontos = `x10 / 10.0` | nenhum |
  | FC e máximo de 30 s | série temporal | `hr_bpm` (telemetria) + `hr_max` (janelas, em degrau) do `$athlete`; linha nos 185 bpm | `$__timeFilter` |
  | Altura significativa | série temporal | `hs_m` da boia; linha nos 8 m | `$__timeFilter` |
  | Late events por atleta | barras | `COUNT` de `late_event` com `LEFT JOIN` aos atletas do leaderboard (0 incluídos) | `$__timeFilter` no `JOIN` |

  - Variável `$athlete`: `SELECT DISTINCT athlete_id FROM athlete_telemetry` (refresh quando o intervalo muda).
  - Intervalo por omissão: `now-30m` até `now+10m`.
- **Alternativas:** fazer o dashboard na interface e confiar no volume; exportar com o data source como variável (`${DS_...}`); lista fixa de atletas; intervalo por omissão "últimos 15 min"; leaderboard filtrado pelo intervalo; omitir os atletas sem late events.
- **Porquê:**
  - **Ficheiro e não interface:** um dashboard feito na interface vive no volume `grafana-data` e perde-se com `down -v`; o ficheiro é versionado, revisto num PR e aparece igual em cada arranque limpo (secção 4.6, D13).
  - **uid fixo do data source:** com uma variável `${DS_...}`, o Grafana pede um data source ao importar e o provisionamento não funciona sem cliques.
  - **Leaderboard sem filtro de tempo:** é o estado atual (D9); não pode desaparecer por o intervalo estar mal escolhido.
  - **Variável lida dos dados:** nada depende da seed (a defesa usa uma seed desconhecida).
  - **`now+10m`:** o simulador põe `t0 = agora`, mas com `--speedup 4` envia 10 min de evento em 2,5 min. Em geral (revisão do #35): uma bateria de H minutos a ×4 dura H/4 min reais, por isso a última leitura fica **¾ × H** à frente do relógio: 7,5 min com H = 10 (cabe em `now+10m`), 15 min com H = 20 (não cabe; alarga-se o intervalo no seletor do Grafana, por exemplo "now+20m"). Mantemos `now+10m` porque o guia e a defesa usam 10 min, e um intervalo maior encolhe o gráfico. Medido na seed 2026: às 23:00:57 a boia já tinha dados até às 23:09:40. Com "últimos 15 min" metade da bateria ficava fora do gráfico (o problema que o guia descreve no V6.2). Com `--speedup 1` (tempo real) a margem não faz mal.
  - **Late com zeros:** um atleta sem barra lê-se como "sem dados" e não como "sem atrasos".
  - **Linhas de 185 bpm e 8 m:** mostram os limites dos alarmes `hr_critical` e `hs_advisory` (D11) no mesmo gráfico.
- **Evidência (2026-11-30):**
  - V1.4: `nazare-heat 4 4`;
  - o Grafana carregou o ficheiro sozinho (pasta `Nazare`, 4 painéis), sem cliques;
  - seed 2026, 10 min, speedup 4; as 6 queries pelo próprio Grafana (`/api/ds/query`, com os macros, intervalo `now-30m..now+10m`): leaderboard 8 linhas (`a07` em 1.º com 15,0 e melhor 8,8); FC do `a01` 1200 linhas (10 min a 2 Hz); máximo de 30 s 20 janelas; boia 141 linhas; late 8 atletas; variável 8 atletas.
  - `verify --seed 2026`: K1–K4, I1–I3, A1–A3 e **G1 `[PASS]`** (4 painéis, 4 com query);
  - arranque limpo (`down -v`, token, dois `up`): o dashboard aparece na pasta `Nazare` e o data source `nazare-influxdb` (SQL) existe, sem cliques;
  - no browser, a lista "Atleta" mostra `a01`–`a08` (a variável SQL funciona) e os 4 painéis têm dados: `evidence/V6_dashboard.png` (seed 2026, atleta `a01`, com a FC acima dos 185 bpm na queda e a boia acima dos 8 m).
- **Atualização (2026-12-01, revisão do #35):**
  - **A variável com o dashboard aberto antes da bateria.** Plataforma limpa (`down -v`, `up -d --build`), dashboard aberto com a lista "Atleta" vazia e os painéis em "No data"; bateria seed 11, 10 min, ×4, **sem recarregar a página**. A lista encheu-se sozinha com `a01`–`a08` e os 4 painéis encheram-se. No Grafana 12, cada refresh de 5 s com um intervalo relativo conta como mudança de intervalo, e a variável com `refresh: 2` volta a ser consultada. Não é preciso `refresh: 1`.
  - **Late events só aparecem ~30 s depois do início:** a tabela `late_event` só existe depois da primeira escrita (o `setup.sh` cria apenas as três tabelas dos alarmes), e o primeiro late só é possível depois de fechar a primeira janela (50 s de evento, ~12,5 s reais a ×4). Até lá a query falha e o painel fica vazio. Todas as seeds têm leituras atrasadas por desenho, por isso não mudámos nada.
  - **Intervalo:** a fórmula ¾ × H está no ponto `now+10m` acima e no D13.

### #15 — E2: InfluxDB parado 60 s (resultados e o que mudou na nossa leitura do lag)
- **Data:** 2026-11-30 · **Quem:** Gonçalo · **DDR:** D10, D11 · **PR/Issue:** #15
- **Decisão (método):**
  - hipótese escrita e confirmada num commit **antes** de correr (`c680085`, 23:32:56 UTC);
  - plataforma limpa, seed 12, 10 min, speedup 4, como no guia (V7.2);
  - um script fez a linha temporal (`stop` aos +64 s, `start` aos +120 s) e registou o lag de todos os consumer groups a cada ~8 s. A evidência fica em `evidence/E2_*`; o script em `evidence/E2/e2_run.sh` (revisão do #36).
- **Alternativas:** fazer a perturbação à mão num segundo terminal (horas imprecisas, sem amostras de lag); medir só no fim com o `verify` (não mostraria o que o Telegraf fez entretanto).
- **Porquê:** o enunciado pede para dizer o que o Telegraf fez com as métricas e com os acks do Kafka durante a paragem. Isso só se vê com amostras durante a paragem, e não com o resultado final.
- **Resultados:**
  - **H1 confirmada:** 27 escritas falhadas (`no such host`), nenhuma métrica descartada. O offset confirmado dos 7 groups do ingest ficou parado e, depois do `start`, o atraso foi escrito em segundos. I1–I3 `[PASS]` com 9510 linhas.
  - **H2 refutada:** previmos que o lag da telemetria parasse perto de 1800 por causa do `max_undelivered_messages = 2000`; subiu até 2954. O lag é *offset confirmado* vs fim do log, por isso conta também o que o Telegraf já leu e tem no buffer sem confirmar. O limite controla a memória do input, não o lag. Para o ver seria preciso a posição de leitura do consumidor ou as métricas internas do ingest.
  - **H3 confirmada, com correção:** o lag do motor não cresceu, mas oscila entre centenas por causa do commit pelo low-water (D6) e só vai a 0 no fim da bateria. As contas dão o intervalo (revisão do #36): a janela aberta mais antiga começa 20 a 50 s de evento antes da watermark, ou seja 5 a 12,5 s reais a ×4, e a ~62–64 msg/s ~310 a ~800 mensagens; observámos 331 a 750.
  - **H4 confirmada em parte:** os 5 alertas chegaram todos às 23:36:01, num lote, 5 s depois do `start`; os plugins não foram descarregados outra vez. O efeito dos contadores em memória não foi observado, porque nenhuma sequência de FC ficou dividida pela paragem: a queda do `a05` (366–378 s de evento) caiu inteira dentro da paragem (~216 a ~440 s de evento) e foi escrita de seguida depois do `start` (prova em `evidence/E2/a05_queda.txt`, revisão do #36).
- **Consequência para o relatório:** D10 ganha a evidência e a correção sobre o que o lag mede. D11 ganha a latência dos alertas durante uma paragem do InfluxDB.
- **Atualização (2026-12-02, enunciado de 24/11):** a hipótese, a observação e a conclusão passaram para um ficheiro curto, `evidence/E2.md` (`git mv` de `E2_stop_influx.md`, por isso o histórico, incluindo o commit da hipótese `c680085`, mantém-se; a hipótese ficou palavra a palavra). A E2b é uma secção curta do `E2.md`; o detalhe continua em `E2b_max_undelivered.md`.

### #16 — E2b (corrida como E4): o `max_undelivered_messages` visto por dentro do Telegraf
- **Data:** 2026-11-30 · **Quem:** Gonçalo · **DDR:** D10 · **PR/Issue:** #16
- **Decisão (escolha da experiência):** de entre as opções (A: medir o limite por dentro; B: publicar a bateria duas vezes; C: parar o Kafka), escolhemos a **A**:
  - testa a explicação que demos à H2 refutada da E2;
  - é da área P2 (D10);
  - tem uma previsão numérica que podia falhar.

  A B testa sobretudo o motor (área P1). A C podia partir o simulador, que não podemos alterar.
- **Decisão (método):**
  - a mesma perturbação da E2, com uma configuração **só da experiência** em `evidence/E4/`: um overlay do compose que monta um conf extra em `/etc/telegraf/telegraf.d/` do `telegraf-ingest`, com `inputs.internal` (`per_instance`) e `outputs.file` para o log;
  - o `compose.yaml` e o `ingest.conf` entregues não mudam;
  - a hipótese e a configuração foram confirmadas num commit antes de correr (`e9bb973`, 23:47:12 UTC).
- **Alternativas de medição:**
  - pôr o `inputs.internal` no `ingest.conf` entregue (mudaria a plataforma por causa de uma experiência);
  - ler a posição do consumidor no Kafka (o `kafka-consumer-groups.sh` só mostra o offset confirmado).
- **Resultados:**
  - **H1 confirmada:** o `metrics_gathered` da telemetria parou em 4805 durante 20 s (cerca de 2000 lidas por confirmar). O buffer chegou a 2153 aos 35 s e subiu devagar até 2255, com os inputs pequenos e as métricas internas, um pouco acima do previsto (2050–2200).
  - **H2 confirmada:** lag 3077 com o buffer em cerca de 2200; cerca de 900 mensagens ficaram no Kafka.
  - **H3 confirmada:** o buffer esvaziou em menos de 10 s; 0 descartadas; I1–I3 `[PASS]`. O input leu 9538 mensagens de telemetria, igual às enviadas (9510 + 28 duplicados), sem releituras.
- **Consequência:** a explicação da E2 fica provada. D10 passa a dizer que o limite protege a memória do Telegraf e que o excesso fica no Kafka: uma paragem longa custa lag, não perdas.
- **Nota de Git:** o ramo `exp/e4-max-undelivered` recebeu `exp/e2-stop-influx` por merge (e não por rebase, que reescreveria a data do commit da hipótese), porque a E4 edita as mesmas linhas de D10, da tabela das experiências e do índice que a E2.
- **Atualização (2026-12-01, revisão do #37): passa a E2b.** O Emerson notou que esta experiência repete a perturbação da E2 (InfluxDB parado 60 s) com mais instrumentação, e que o enunciado pede uma quarta experiência *diferente*. Fica como continuação da E2: os ficheiros passam de `evidence/E4_*` e `evidence/E4/` para `evidence/E2b_*` e `evidence/E2b/` (`git mv`, o histórico mantém-se; os cabeçalhos das saídas gravadas ficam com o nome antigo). A E4 passa a ser **o InfluxDB parado a meio da queda severa**, que testa os contadores em memória do plugin (D11, por confirmar na E2), numa tarefa própria com a hipótese escrita primeiro. A H2 fica com a conta alinhada no tempo: às 23:50:00, lag ≈ 3077 − 3 s × 62 ≈ 2890 e telemetria no buffer ≈ 2000, logo ~890 no Kafka.

### #17 — README: arranque a partir de uma cópia limpa nos três sistemas
- **Data:** 2026-12-01 · **Quem:** Gonçalo · **DDR:** D13 · **PR/Issue:** #17
- **Decisão:** o `README.md` (em português) dá, para cada passo, o **comando e o resultado esperado**, com blocos separados para PowerShell e macOS/Linux só onde a sintaxe difere (`${PWD}` / `$PWD`, `Get-Content` / `cat`). Os passos são:
  1. token;
  2. `up --build` e `ps -a`;
  3. segundo `up`;
  4. probe;
  5. bateria;
  6. `verify`;
  7. onde ver;
  8. parar e recomeçar.

  Inclui também a regra dos line endings com um comando de verificação, uma tabela de problemas comuns, o mapa do repositório e como repetir a E2 e a E4 (hoje E2b, decisão #16).
- **Escolhas:**
  - **Windows só com PowerShell:** o `cmd.exe` não expande `${PWD}` e daria outra sintaxe para cada comando. Uma só shell por sistema evita erros de aspas.
  - **Não é preciso Python no anfitrião:** o token, o simulador, o probe e o `verify` correm em contentores. Só os testes do motor (opcionais) precisam de Python.
  - **Linux:** o token é criado por um contentor que corre como root, por isso `token.env` e `secrets/` ficam com dono root. Substitui-se com o próprio comando `--force` e não à mão.
  - **Os requisitos que vinham no rascunho** (~8 GB de memória, as portas, internet para o `alarms-init`) mantêm-se; não foram inventados requisitos.
- **Alternativas:** README em inglês; scripts `start.sh` / `start.ps1` que escondem os comandos; instruções só para um sistema.
- **Porquê:** o README é um entregável (secção 7) e a avaliação da Parte A inclui que as instruções funcionem em mais de uma plataforma (guia V8.2). Mostrar o comando exato e o resultado esperado é o que permite a um estranho saber se correu bem. Scripts extra seriam mais um sítio onde algo pode falhar na defesa (por exemplo, os `.ps1` com CRLF).
- **Evidência (2026-12-01):**
  - cópia limpa feita como o zip da entrega (`git archive HEAD`, mais o README novo): sem `aulas/`, sem `token.env` nem `secrets/admin-token.json`, sem `apiv3_`, `.sh` em LF;
  - o README seguido **à letra** nessa cópia, no macOS:
    - token `Wrote …`;
    - dois `up` com os 3 jobs `Exited (0)` e os 8 serviços `Up`;
    - probe 7/7;
    - seed 11: 9713 mensagens, e depois de 90 s o `verify` com K1–K4, I1–I3 e A1–A3 `[PASS]` (G1 em aviso só porque o dashboard ainda está no PR #35);
    - Grafana e Explorer a responder (200);
    - 5 alertas no webhook;
    - `down -v` sem contentores nem volumes a sobrar;
  - as 6 imagens fixas existem em `amd64` e `arm64` (`docker buildx imagetools inspect`);
  - Windows e Linux: lidos "como um estranho" (V8.2), comando a comando; não foram executados por falta de máquina.
- **Atualização (2026-12-01, revisão do #38):**
  - **Token depois de `down -v`.** O README dizia que era preciso gerar um token novo; o Emerson notou que não, e o guia (V3.1) diz o mesmo. Teste:
    - (A) `down -v` → `up -d --build` **sem** gerar token: os 3 jobs `exit 0`, os ficheiros do token ficam iguais (mesmo hash) e uma query com o `token.env` dá HTTP 200. O servidor novo adota o `secrets/admin-token.json` no primeiro arranque.
    - (B) `make_token.py --force` **sem** `down -v` → `up -d`: o `influxdb3-init` sai com `Exited (1)` e `401 Unauthorized`, o `alarms-init` e o `telegraf-ingest` ficam em `Created`, o `up` devolve 1 e a query dá 401. Esta é a armadilha real.
    - O README (nota do passo 1, secção 7 e tabela de problemas) e a linha do `CLAUDE.md` passam a dizer isto.
  - **`core.autocrlf`:** tirada a frase do `git config core.autocrlf false` (sem `--global` dá erro fora de um repositório, e o `.gitattributes` com `eol=lf` já força LF no checkout).
  - **Testes do motor sem Python local:** acrescentado o comando do enunciado com `python:3.11-slim`.
  - **E4 → E2b:** a secção "Repetir as experiências" segue o novo nome (decisão #16) e aponta para o script da E2.

### #18 — Checkpoint C: três seeds, uma plataforma limpa por seed
- **Data:** 2026-12-01 · **Quem:** Gonçalo (issue conjunta) · **DDR:** — · **PR/Issue:** #9
- **Decisão:**
  1. Correr três seeds: **2026**, **11** e **7**. A issue pede 2026 e 11; o guia (V5) pede uma seed que não seja a 2026 e uma segunda numa plataforma limpa. A 7 nunca tinha sido usada (o E2 e o E4 usaram a 12).
  2. Uma plataforma limpa por seed: `down -v` → `make_token.py --force` → `up -d --build` → os três jobs `exited (0)` → simulator → `verify`. O `verify` espera uma só heat no Kafka e no InfluxDB.
  3. Esperar 90 s depois do fim do simulator antes do `verify`, para darem entrada as últimas janelas e escritas. Se um hard check falhasse, havia uma segunda tentativa 60 s depois, registada no ficheiro. Não foi preciso.
  4. Cada ficheiro guarda a saída completa do `verify`, com um cabeçalho (comando, commit, espera) e `exit code` no fim, como pede o guia.
- **Alternativas:** só a seed 11, como na tabela final do guia; várias seeds sobre a mesma plataforma (o `verify` falharia, porque espera uma heat).
- **Porquê:** a defesa usa uma seed desconhecida. Passar em três seeds diferentes, a partir de zero, mostra que nada depende da 2026 e que o arranque não tem passos manuais.
- **Evidência:** `evidence/V5_verify_seed2026.txt`, `V5_verify_seed11.txt` e `V5_verify_seed7.txt`, sobre o `dev` em `048f6f6`. K1–K4, I1–I3 e A1–A3 `[PASS]` à primeira tentativa, `exit code: 0` nas três. Late: 52, 43 e 35; contado + late = 9510 = enviado em todas. G1 dá `warn` (0 painéis) porque o dashboard ainda não está no `dev` (PR #35).

### #19 — E4: a mesma bateria publicada duas vezes (idempotência de ponta a ponta)
- **Data:** 2026-12-01 · **Quem:** Gonçalo · **DDR:** D9, D11 (e D5, do motor) · **PR/Issue:** #16
- **Decisão (escolha da experiência):** publicar a bateria duas vezes, um dos exemplos do enunciado. Foi a preferência do Emerson na revisão do #37, depois de a primeira ideia (InfluxDB reiniciado a meio da queda severa, para testar os contadores em memória do D11) ter o mesmo problema da E2b: usava o mesmo comando da E2. Esta é uma perturbação diferente (nada é parado; a entrada é duplicada na origem) e testa três sítios ao mesmo tempo: o motor (D5), o InfluxDB (D9) e os alarmes (D11).
- **Decisão (método):**
  - plataforma limpa; seed 12, 10 min, `--speedup 4`, a mesma heat da E2, que dá os valores de referência;
  - o simulador corre duas vezes com o **mesmo `--t0`**, para as duas cópias serem iguais mensagem a mensagem (sem `--t0` cada corrida começa noutra hora e seria outra heat). Com `--speedup` diferente de 1, o simulador marca o ritmo a partir do momento em que arranca, por isso o `--t0` só fixa os `ts`;
  - a cópia 2 começa depois de a cópia 1 estar processada (90 s e um `verify`); fotografias antes e depois da cópia 2 (tópicos, tabelas, alertas, estatísticas do motor) e um `verify` no fim (`evidence/E4/e4_run.sh`);
  - as previsões dos alarmes saem de um modelo da regra do plugin aplicado às mensagens do simulador (`evidence/E4/e4_predict.py`). Validado na cópia 1 contra a E2: prevê exatamente os alertas que a E2 recebeu (`hr_critical` 194.3 e 192.8, `hs_advisory` 10.19 e 10.09).
  - a hipótese, o script e o modelo foram confirmados num commit antes de correr.
- **Alternativas:** reiniciar o InfluxDB a meio da queda severa (fica como limitação: os contadores em memória do D11 continuam por confirmar); parar o Kafka (podia partir o simulador, que não podemos alterar); mudar a allowed lateness (área do motor e muda a plataforma entregue).
- **Porquê:** com entrega *at-least-once*, a mesma mensagem pode chegar duas vezes. A pergunta que interessa é onde a plataforma é idempotente e onde não é, e esta experiência mede-o em cada camada com uma previsão que pode falhar (em particular, os valores "ultima" dos alertas da cópia 2).
- **Resultados (2026-12-01, 20:25–20:36 UTC; `evidence/E4_*`):**
  - **H1 confirmada:** na cópia 2 o motor deu `dup` +9511 e `late` +27 (as 9538 mensagens), `ok` +0, e não publicou janelas nem leaderboard (os tópicos ficaram em 160 e 82); as 27 notas foram ignoradas (revisões já aplicadas). `RestartCount` 0.
  - **H2 confirmada:** todas as tabelas com as mesmas contagens (telemetria 9510, janelas 160 com soma 9483, late 27, leaderboard 82, boia 141, ride 24).
  - **H3 confirmada:** o `verify` deu as mesmas linhas nas duas vezes (K1–K4, I1–I3, A1–A3 `[PASS]`, exit 0).
  - **H4 confirmada, com os valores exatos do modelo:** webhook 5 → 9. Os `hr_critical` da cópia 2 trazem "ultima 193.2" e "ultima 191.0" (6.ª e 16.ª leituras da queda), porque o contador continuou do 4 deixado pela cópia 1; os `hs_advisory` repetiram-se iguais; o `signal_lost` não repetiu.
- **Consequência para o relatório:** D9 ganha a prova de que uma carga repetida não cria linhas (nem no leaderboard, porque o motor deduplica antes). D11 ganha a prova de que os alarmes não são idempotentes e de que os contadores ficam em memória entre escritas. Limitações: uma carga repetida duplica os alertas sobre dados em bruto; o comportamento dos contadores num reinício do InfluxDB continua por confirmar.
- **Atualização (2026-12-02, enunciado de 24/11):** o ficheiro passou a `evidence/E4.md` (`git mv` de `E4_heat_twice.md`; hipótese palavra a palavra, commit `8b28c0b`), mais curto, com uma nota de que a deduplicação das janelas é do D3 (revisão do #41).

### #20 — Checkpoint D: arranque limpo numa cópia como o zip, e versões registadas
- **Data:** 2026-12-01 · **Quem:** Gonçalo · **DDR:** D13 (e D11) · **PR/Issue:** #11
- **Decisão:**
  1. A prova corre numa **cópia limpa** feita com `git archive` (como o zip da entrega: sem `aulas/`, sem `token.env` nem `secrets/admin-token.json`), com um token novo nessa cópia. Na pasta de trabalho haveria token, volumes e imagens de corridas anteriores, que é o que o guia diz que faz uma defesa falhar.
  2. A sequência é a da defesa (secção 8; guia V3, V4, V6): `down -v` → token → `up -d --build` → segundo `up` → verificações do V4 e probe, **antes** de qualquer bateria → simulador (seed 11, ×4) → 90 s → `verify` → webhook e métricas da plataforma. Nenhum passo à mão; as duas screenshots (dashboard vazio e com dados, sem recarregar a página) só olham.
  3. O ramo junta o do dashboard (PR #35), porque a prova tem de incluir os quatro painéis.
  4. **Versões (secção 3.1):** `docker compose images` e `docker image ls --digests`; os pacotes do `alarms-init` lidos do `pip freeze` do ambiente do Processing Engine (`/plugins/.venv`); os plugins `gh:` não ficam guardados no contentor, por isso registamos o commit do ramo `main` do `influxdata/influxdb3_plugins` à hora da corrida e o sha256 dos dois ficheiros.
- **Alternativas:** provar na pasta de trabalho (com restos de corridas anteriores); usar a seed 2026 (a defesa usa outra); não registar os plugins (são descarregados em cada arranque e podem mudar).
- **Porquê:** o Checkpoint D (Parte D.3) e o V3 pedem que um só comando, a partir do nada, ponha tudo de pé, e que os alarmes e o dashboard funcionem "without any other action". As versões registadas são a forma de saber o que mudou se um alarme deixar de funcionar.
- **Evidência (2026-12-01, 20:44–20:56 UTC, `fb1dd19`):**
  - `evidence/D_clean_start.txt`: sem token na cópia; dois `up` com os 3 jobs `exit 0` (o segundo com `exists` nos 4 triggers); probe 7/7; seed 11 (9713 mensagens); `verify` com K1–K4, I1–I3, A1–A3 e **G1 `[PASS]`** (4 painéis, 4 com query), exit 0;
  - `evidence/V4_setup.txt`: 8 tópicos; as 3 tabelas dos alarmes (e já as `internal_*` do `telegraf-edge`); o log do `alarms-init` sem `FAILED`; Grafana `database: ok` e o dashboard `nazare-heat` sem login, na pasta `Nazare`, 4 painéis com query;
  - `evidence/V4_dashboard_empty.png`: os 4 painéis com "No data" e um aviso: até à primeira escrita as colunas dos campos ainda não existem (as tabelas são criadas só com as tags) e `leaderboard` e `late_event` ainda não existem, por isso as queries falham. Desaparece com os primeiros dados;
  - `evidence/V6_webhook.txt`: 5 alertas (`signal_lost` `a04`, 2 × `hr_critical` `a07`, 2 × `hs_advisory` `b01`) e um payload completo;
  - `evidence/V6_platform_metrics.txt`: mensagens `internal_*` do `telegraf-edge` no tópico e as tabelas `internal_*` ao lado das 6 medições do contrato;
  - `evidence/V6_dashboard_clean_start.png`: os 4 painéis com dados sem intervenção (atleta `a07`; a soma dos late events por atleta dá 43, o K3 do `verify`);
  - `evidence/D_images.txt`: imagens `arm64` com digests; `influxdata-plugin-utils==0.5.0`, `requests==2.34.2`, `httpx==0.29.0`, `twilio==9.13.0`; `influxdb3_plugins` em `c95d8c9` (os dois plugins sem alterações desde agosto de 2026).
- **Consequência:** D13 fica completo (escolha, alternativas, justificação com os riscos, evidência). O relatório passa as 8 páginas: o corte de D9–D11 (#18) é necessário antes da entrega.
- **Atualização (2026-12-01, revisão do #42):**
  - D13 dizia que as imagens fixas e os digests *impedem* que um `pull` mude o comportamento. Não impedem: o `compose.yaml` usa tags, que recebem patches (`telegraf:1.40` já resolve para 1.40.4). Os digests dão **rastreabilidade** (sabemos o que correu e detetamos uma mudança). Impedir exigia `imagem@sha256:…`, que não usamos para não fugir às versões da secção 3.1; passa para os riscos que ficam, ao lado dos plugins `gh:` e do token por variável de ambiente.
  - Webhook: foram **5 alertas** (o `D_clean_start.txt` contava 7 linhas com `"message"`, 2 delas do payload de exemplo); a linha foi corrigida, e o `V6_webhook.txt` fica só com o primeiro payload completo (o segundo estava cortado a meio).
  - Fica por decidir (opcional, depois do corte do relatório): criar no `influxdb3-init` também os campos e as tabelas `leaderboard` e `late_event`, para o dashboard vazio mostrar "No data" sem aviso. Só com os tipos exatamente iguais aos que o Telegraf escreve, senão as escritas falham.

### #21 — E1: o motor morto a meio de uma bateria (custa tempo, não dados)
- **Data:** 2026-12-02 · **Quem:** Emerson · **DDR:** D6 (e D3, D4, D5, D9, D11) · **PR/Issue:** #13
- **Decisão:** manter o desenho do D6 (at-least-once, commit no low-water, estado idempotente), agora com a regra de espera do D4 (#13, atualização de 2026-12-02). Não acrescentamos um registo do leaderboard já publicado.
- **Experiência:** plataforma limpa, seed 12, 10 min, `--speedup 4`; `kill` aos 309 s de evento, `start` aos 474 s (41 s morto). Detalhe em `evidence/E1.md`.
- **Resultado:**
  - `verify` com tudo `[PASS]`: 9483 + 27 = 9510. Antes do kill 4312 + depois 5171 = 9483.
  - 558 mensagens por confirmar no kill (previsto: 320–800); 72 janelas recuperadas.
  - **H4 refutada em parte:** o leaderboard recuou, mas com 54 mensagens novas e não ~82. A releitura é feita por partição (notas P0, notas P1, controlo) e não pela ordem original.
  - Não previsto: uma leitura `late` publicada duas vezes, com a mesma chave (28 mensagens, 27 chaves, 27 linhas no InfluxDB).
- **Alternativas:** recuperar o leaderboard do seu tópico compactado para não repetir linhas. Evitava o recuo, mas o tópico só tem o total por atleta e não a revisão de cada onda, que o merge precisa (D5): era preciso ler as notas na mesma.
- **Porquê:** o recuo durou menos de 1 ms, as linhas a mais não mudam a última por atleta, e o I3 passa.
- **Consequência (defesa):** com o motor morto, o `hr_critical` e o `hs_advisory` continuam a horas, porque leem a telemetria e a boia em bruto. O `signal_lost` depende das janelas e atrasa-se tanto quanto o motor. O `start` tem de ser dado antes dos 620 s de evento (cerca de 2 min 35 s reais depois de a bateria começar, a ×4).

### #22 — E3: reler a telemetria desde o início, depois e a meio da bateria
- **Data:** 2026-12-02 · **Quem:** Emerson · **DDR:** D6 (e D4, D5, D7, D9) · **PR/Issue:** #14
- **Decisão:** nada muda no motor. Acrescentámos à E3 do enunciado a E3b (o mesmo reset com a bateria a decorrer), porque o guia diz que a defesa pode fazê-lo.
- **Resultado** (seed 12, 10 min, `--speedup 4`; detalhe em `evidence/E3.md`):
  - **E3:** motor novo com `ok` 0, `late` 27, `dup` 9511; `verify` e conteúdo dos tópicos e tabelas iguais antes e depois.
  - **E3b:** `stop` aos 312 s de evento, 37 s parado; 72 janelas recuperadas (4312 leituras) + `ok` 5171 = 9483; `verify` com tudo `[PASS]`; atraso de 7300 mensagens recuperado em menos de 2,5 s.
- **Porquê funciona:** uma leitura só fica contada quando a sua janela é publicada com a máscara (D7). O offset confirmado só decide quanto se relê: reler a mais é inofensivo, começar tarde demais perde leituras (D6).
- **Cuidado na defesa:** o `verify` passa mesmo que o motor não volte a arrancar (aconteceu-nos). Confirmar sempre com `docker compose ps scoring-engine`, o lag a 0 e os contadores no log. Colar um comando de cada vez, ou usar `exec -T`: o `docker compose exec` pode consumir as linhas coladas a seguir.

### #23 — Relatório em 8 páginas: cada DDR com ¼ de página
- **Data:** 2026-12-02 · **Quem:** Gonçalo (os seus DDR; o Emerson corta os dele no PR do D6) · **DDR:** todos · **PR/Issue:** #18
- **Decisão:**
  1. Cada entrada do DDR fica com cerca de ¼ de página (~160–200 palavras com 10 pt e margens de 2 cm), como pede a secção 5 do enunciado ("one entry of 1/4 a page"): a escolha, uma linha de alternativas, o argumento central com uma fonte do `refs.bib` e uma linha de evidência com números e ficheiros.
  2. Cada entrada responde explicitamente à pergunta da tabela da secção 5.
  3. O detalhe (contas, cenários, observações, histórico das revisões) fica no `DECISIONS.md` e em `evidence/`, que o relatório cita; não se perde nada.
  4. Primeiro passo (este PR): D1, D2 e D7 escritos de raiz; D8, D9, D10, D11 e D13 cortados; o índice de evidências corrigido (a primeira coluna era `l` e não partia linhas, por isso a coluna das descrições ficava sem largura e a tabela saía depois da bibliografia, cortada).
- **Alternativas:** manter os DDR longos e cortar as experiências ou o índice (são entregáveis pedidos); letra menor ou margens mais estreitas (contorna a regra sem a cumprir).
- **Porquê:** com os DDR longos o relatório tinha 9 páginas e ainda faltavam a introdução, o diagrama, as Limitações, a E1 e a E3. Com ¼ de página por DDR, os 13 ocupam ~3,3 páginas e o resto cabe nas 8.
- **Evidência:** o relatório compila com 7 páginas neste ramo, sem avisos de tabela; o índice aparece completo na secção 5. Os meus DDR ocupam entre ¼ e ⅓ de página cada (medido no PDF).
- **Atualização (2026-12-02): enunciado de 24/11.** A Parte F passou a dizer que o relatório tem **só o DDR (D1–D13), ¼ de página por entrada, no máximo 4 páginas em PDF**, e que as experiências e a restante evidência ficam fora dele (`evidence/E1.md…E4.md` e `evidence/`). O professor disse-nos que não é preciso capa e que as referências podem ser curtas. Por isso:
  - saíram do relatório a introdução, a arquitetura (diagrama), a tabela das experiências, o índice de evidências e as limitações; o diagrama (em texto) e as limitações passaram para o `README.md`, onde continuam úteis para a defesa;
  - a capa passou a uma linha de título; as referências usam `abbrvnat` em letra pequena;
  - os DDR da plataforma (D1, D2, D7–D11, D13) passaram a ~¼ de página real; o D2 foi reescrito para os oito tópicos (porque têm números de partições diferentes, pergunta nova do D2);
  - o PDF tem 4 páginas, já com as referências, antes do corte dos DDR do motor (D3–D6, D12, do Emerson).

### #24 — Corte dos DDR do motor e confirmação das referências
- **Data:** 2026-12-12 · **Quem:** Emerson · **DDR:** D3, D4, D5, D6, D12 · **PR/Issue:** #18, #19
- **Decisão:**
  1. D3, D4, D5, D6 e D12 passam a cerca de ¼ de página, com o critério da decisão 23: cada entrada responde à pergunta da secção 5 do enunciado. O detalhe fica neste ficheiro e em `evidence/`.
  2. Os dois `\todo` (D3 e D5) foram trocados pelos resultados do `verify` nas três seeds (`evidence/V5_*`).
  3. Em D6, o commit do menor offset ainda por guardar passa a citar Kreps et al. (secção 3.1: "checkpoint the smallest offset of the unflushed messages"), que o diz diretamente, em vez do MillWheel.
  4. Saem do `refs.bib` as duas entradas que ninguém cita (Flink e Gorilla).
- **Referências:** autores, título, revista, volume, páginas e ano confirmados no Crossref para as que têm DOI. O artigo do Kafka (NetDB 2011) e o do Docker (Linux Journal) não foram confirmados por DOI; o do Kafka foi confirmado no próprio PDF. Procurámos no texto a afirmação citada: ordem só dentro da partição e offset do consumidor (Kreps); compactação por chave (Wang); event time (Akidau 2015); low watermark (Akidau 2013); indicadores de progresso (Li); comutativo, associativo e idempotente (Shapiro, na versão INRIA RR-7687); não associatividade (Goldberg). De Helland só vimos a introdução.
- **D8 e D13 (do Gonçalo, a confirmar por ele na revisão):** citavam só uma norma do NIST e a Linux Journal, que não são revistas por pares. Cada um ganhou uma fonte que o é: Nam et al., USENIX ATC 2020 (ataques a partir de um contentor comprometido aos vizinhos da mesma rede; lido no texto) e Cito et al., MSR 2017 (a falta de versões fixas é o defeito mais comum nos Dockerfiles, 28,6%; visto só no resumo). As duas fontes antigas ficam como complemento.
- **Evidência:** o PDF passa de 5 para 4 páginas (a última com menos de metade), sem linhas fora da margem nem citações por resolver.

### #25 — Validação final a partir do zip e como se constrói a entrega
- **Data:** 2026-12-12 · **Quem:** Emerson (o Gonçalo repete noutro sistema, V8.2) · **DDR:** — · **PR/Issue:** #20
- **Decisão:**
  1. O zip é feito com `git archive`, nunca a partir da pasta de trabalho. Só entram ficheiros que estão num commit, por isso `token.env`, `secrets/admin-token.json` e `__pycache__` não podem lá ir parar. A pasta `aulas/` fica de fora (`export-ignore`).
  2. O relatório entra à parte, como `report.pdf` na raiz, porque o PDF não está no git:
     ```
     git archive --format=zip --add-file=report.pdf -o SIC_Nazare_2023108722_2024208164.zip main
     ```
     (`report.pdf` é a cópia de `report/relatorio.pdf`, acabado de compilar com `latexmk`.)
  3. O zip entregue sai do `main`, depois do PR `dev` → `main`. O V1 repete-se nesse zip.
  4. As evidências `V5_verify_*` são substituídas pelas de hoje: as antigas eram de 2026-12-01, antes da correção do motor do PR #48.
- **Alternativas:** comprimir a pasta no Explorador (levaria o token, o `.git` e ficheiros do OneDrive); versionar o PDF (ficava desatualizado em relação ao `.tex`).
- **Porquê:** o guia pede que o ensaio se faça a partir do arquivo, numa pasta nova, sem corrigir nada à mão (V8.1). É assim que a equipa docente vai abrir o trabalho.
- **O que o ensaio mostrou fora do código:** a porta 3000 estava ocupada por um contentor de outro projeto, que arranca sozinho com o Docker, e o comando do guia para ver as portas (`Get-NetTCPConnection`) não o mostrou. Antes da defesa, confirmar com `docker ps` que 3000, 8181, 8888 e 9094 estão livres.
- **Evidência:** `evidence/V1_package.txt`; `evidence/V5_verify_seed11.txt`, `V5_verify_seed2026.txt` e `V5_verify_seed7.txt` (tudo `[PASS]`, à primeira); `evidence/V8_rehearsal.txt` (arranque, segundo `up`, probe e o ensaio com a seed 42, com crash do motor a meio da bateria). Testes do motor repetidos na cópia do zip: 39 OK e `all runs passed`, também com as seeds 11, 42 e 777.
