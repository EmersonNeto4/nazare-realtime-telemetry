# E2b: o `max_undelivered_messages` visto por dentro do Telegraf

Continuação da E2; DDR D10. **Corrida como E4** (issue #16, PR #37) e renomeada E2b na revisão do #37 (2026-12-01): repete a perturbação da E2 com mais instrumentação, por isso não conta como a quarta experiência. A E4 passa a ser outra (InfluxDB parado a meio da queda severa, D11). A hipótese continua a ser a que foi escrita antes de correr (commit `e9bb973`). Os ficheiros chamavam-se `E4_*` e `E4/`; os cabeçalhos das saídas gravadas (`E2b_buffer.txt`, `E2b_timeline.txt`, `E2b_verify_seed12.txt`) ficam como foram escritos, com o nome antigo.

**Porquê esta experiência.** Na E2 previmos que o lag da telemetria parasse perto de 1800 por causa de `max_undelivered_messages = 2000`, e ele subiu até 2954 (H2 refutada). Explicação proposta: o lag mede *offset confirmado* vs fim do log, e conta também o que o Telegraf já leu e não confirmou. O limite controla quanto o input lê sem confirmar (a memória), não o lag. A E2b testa essa explicação, medindo o buffer do próprio `telegraf-ingest`.

**Método.** A mesma perturbação da E2 (plataforma limpa, seed 12, 10 min, `--speedup 4`, `docker compose stop influxdb3-core` aos ~60 s e `start` aos ~120 s), com uma configuração **só da experiência** que faz o ingest escrever no seu log, a cada 10 s, o `internal_write.buffer_size` (métricas lidas e ainda não escritas) e o `internal_gather.metrics_gathered` de cada input. Ficheiros: `E2b/e2b_internal.conf` e `E2b/compose.e2b.yaml` (overlay: `docker compose -f compose.yaml -f evidence/E2b/compose.e2b.yaml …`). O `compose.yaml` e o `telegraf/ingest.conf` entregues não mudam.

## 1. Hipótese (escrita antes de correr; ver a data do commit)

**H1. O buffer pára no limite.** Com o InfluxDB parado, o `buffer_size` do output `influxdb_v3` do ingest sobe e estabiliza perto de 2000 + um pouco: cerca de 2000 da telemetria (o seu `max_undelivered_messages`) mais o que os inputs pequenos acumulam abaixo dos seus limites (janelas, boia, platform, leaderboard: dezenas cada). Estimativa: **2050–2200**, atingidos cerca de 30–35 s depois da paragem (2000 ÷ ~64 leituras/s).

**H2. O lag continua a subir na mesma.** Como na E2, o lag no Kafka continua a crescer ao ritmo da produção. A diferença entre os dois números é a prova: o lag conta o que não foi confirmado, o buffer conta o que foi lido. O que fica no Kafka e não no buffer é o que o limite poupou à memória do Telegraf.

**H3. Recuperação.** Depois do `start`, o buffer esvazia em segundos e o input da telemetria volta a ler. I1–I3 passam.

**Onde podemos estar errados:** o Telegraf pode contar o buffer de outra forma (por exemplo, por lote); as métricas internas são recolhidas a cada 10 s e podemos falhar o pico; o `max_undelivered_messages` conta mensagens do Kafka e não métricas (aqui é 1 para 1, porque cada mensagem JSON dá uma métrica).

## 2. Execução (2026-11-30, UTC)

Plataforma limpa com o overlay (na altura `COMPOSE_FILE=compose.yaml:evidence/E4/compose.e4.yaml`, hoje `evidence/E2b/compose.e2b.yaml`; `down -v`, token novo, `up -d --build`). O ingest arrancou com `Loaded inputs: internal kafka_consumer (7x)` e `Loaded outputs: file influxdb_v3`. A mesma linha temporal da E2 (`E2b_timeline.txt`):

| Hora | t | Ação |
|---|---|---|
| 23:48:10 | 0 s | simulador `--seed 12 --heat-minutes 10 --speedup 4` |
| 23:49:15 | +65 s | `docker compose stop influxdb3-core` |
| 23:50:11 | +121 s | `docker compose start influxdb3-core` (`healthy` às 23:50:17) |
| 23:51:43 | +213 s | simulador terminou (9708 mensagens: 9510 leituras únicas + 28 duplicados); lag 0 em todos os groups do ingest |
| 23:52:43 | +273 s | `verify --seed 12 --heat-minutes 10` |

No fim, `docker compose down -v` (a plataforma da experiência não fica).

Ficheiros: `E2b_buffer.txt` (buffer e contadores do ingest a cada 10 s), `E2b_timeline.txt` (lag dos consumer groups a cada ~8 s), `E2b_verify_seed12.txt`, `E2b/` (configuração só da experiência).

## 3. Observações

As duas séries lado a lado (`E2b_buffer.txt` e `E2b_timeline.txt`):

| Hora | buffer do ingest | telemetria lida (acumulado) | escritas (acumulado) | lag da telemetria no Kafka |
|---|---|---|---|---|
| 23:49:10 | 127 | 2542 | 2643 | 167 |
| **23:49:15** | *stop* | | | |
| 23:49:20 | 394 | 3181 | 3071 | 752 (23:49:26) |
| 23:49:30 | 1085 | 3824 | 3071 | 1348 (23:49:35) |
| 23:49:40 | 1751 | 4450 | 3071 | 1895 (23:49:44) |
| 23:49:50 | **2153** | **4805** | 3071 | 2472 (23:49:54) |
| 23:50:00 | 2209 | **4805** | 3071 | **3077** (23:50:03) |
| 23:50:10 | 2255 | **4805** | 3071 | — |
| **23:50:11** | *start* | | | |
| 23:50:20 | 114 | 6943 | 7387 | 1327 (23:50:18) → 235 (23:50:28) |
| 23:51:30 | 0 | 9538 | 10374 | 0 |

- **O input da telemetria parou de ler.** `metrics_gathered` ficou em 4805 de 23:49:50 a 23:50:10. A telemetria que tinha sido escrita antes da paragem era cerca de 2800 (2542 lidas às 23:49:10, mais ~5 s a ~64/s, menos o que estava em voo). 4805 − ~2800 ≈ **2000 lidas e não confirmadas**: o `max_undelivered_messages` da telemetria.
- **O buffer estabilizou.** Subiu ~65/s até 2153 (35 s depois da paragem) e daí cresceu só ~5/s (2209, 2255): eram os inputs pequenos (boia, janelas, leaderboard, platform), ainda abaixo dos seus limites, e as próprias métricas internas do ingest.
- **O lag continuou a subir:** 3077 às 23:50:03, quando o buffer tinha ~2200. Com os números alinhados no tempo (revisão do #37): às 23:50:00 o lag seria ≈ 3077 − 3 s × 62 ≈ 2890, e a telemetria no buffer era ≈ 2000 (o limite; os ~200 restantes do buffer são dos outros inputs). Cerca de **890 mensagens de telemetria ficaram no Kafka** e não na memória do Telegraf. (Subtrair diretamente 3077 − 2209 dá quase o mesmo, mas por coincidência: mistura horas diferentes e o buffer de todos os inputs.)
- **Nada foi descartado** (`metrics_dropped = 0`; o `buffer_limit` é 50000). Depois do `start`, o buffer esvaziou em menos de 10 s (2255 → 114, com 4316 escritas nesses 10 s).
- **Nenhuma releitura:** o input da telemetria leu, no total, 9538 mensagens = 9510 + 28 duplicados enviados pelo simulador.
- **verify:** K1–K4, I1–I3 e A1–A3 `[PASS]` (`I1 9510 rows, expected 9510`). G1 em aviso só porque este ramo ainda não tem o dashboard do PR #35.

## 4. Conclusão

| Hipótese | Resultado |
|---|---|
| **H1** o buffer pára perto de 2050–2200, ~30–35 s depois da paragem | **Confirmada.** O input da telemetria parou de ler com ~2000 mensagens por confirmar; o buffer chegou a 2153 aos 35 s. Depois continuou a subir devagar (~5/s, até 2255), um pouco acima do previsto, por causa dos inputs pequenos e das métricas internas, que não chegam aos seus limites numa paragem de 60 s. |
| **H2** o lag continua a subir | **Confirmada.** Às 23:50:00, lag da telemetria ≈ 2890 e telemetria no buffer ≈ 2000: ~890 ficaram no Kafka. |
| **H3** recuperação em segundos; I1–I3 passam | **Confirmada.** Buffer de 2255 para 114 em menos de 10 s; I1–I3 `[PASS]`. |

**A explicação proposta depois da E2 está certa.** O `max_undelivered_messages` limita o que cada input lê sem confirmar e, com isso, a memória do Telegraf durante uma paragem do InfluxDB. O lag do consumer group não mostra esse limite, porque conta tudo o que não foi confirmado, esteja no Kafka ou no buffer. Quem guarda o excesso é o Kafka, que é para isso que serve como log durável (D1, D10). Com o limite a 2000 na telemetria e o `metric_buffer_limit` a 50000, o buffer nunca se aproxima do ponto em que o Telegraf começaria a descartar métricas: uma paragem longa custa lag no Kafka, não perdas.
