# E4: o `max_undelivered_messages` visto por dentro do Telegraf

Parte E do enunciado (experiência à nossa escolha); issue #16; DDR D10.

**Porquê esta experiência.** Na E2 previmos que o lag da telemetria parasse perto de 1800 por causa de `max_undelivered_messages = 2000`, e ele subiu até 2954 (H2 refutada). Explicação proposta: o lag mede *offset confirmado* vs fim do log, e conta também o que o Telegraf já leu e não confirmou. O limite controla quanto o input lê sem confirmar (a memória), não o lag. A E4 testa essa explicação, medindo o buffer do próprio `telegraf-ingest`.

**Método.** A mesma perturbação da E2 (plataforma limpa, seed 12, 10 min, `--speedup 4`, `docker compose stop influxdb3-core` aos ~60 s e `start` aos ~120 s), com uma configuração **só da experiência** que faz o ingest escrever no seu log, a cada 10 s, o `internal_write.buffer_size` (métricas lidas e ainda não escritas) e o `internal_gather.metrics_gathered` de cada input. Ficheiros: `E4/e4_internal.conf` e `E4/compose.e4.yaml` (overlay: `docker compose -f compose.yaml -f evidence/E4/compose.e4.yaml …`). O `compose.yaml` e o `telegraf/ingest.conf` entregues não mudam.

## 1. Hipótese (escrita antes de correr; ver a data do commit)

**H1. O buffer pára no limite.** Com o InfluxDB parado, o `buffer_size` do output `influxdb_v3` do ingest sobe e estabiliza perto de 2000 + um pouco: cerca de 2000 da telemetria (o seu `max_undelivered_messages`) mais o que os inputs pequenos acumulam abaixo dos seus limites (janelas, boia, platform, leaderboard: dezenas cada). Estimativa: **2050–2200**, atingidos cerca de 30–35 s depois da paragem (2000 ÷ ~64 leituras/s).

**H2. O lag continua a subir na mesma.** Como na E2, o lag no Kafka continua a crescer ao ritmo da produção. A diferença entre os dois números é a prova: o lag conta o que não foi confirmado, o buffer conta o que foi lido. O que fica no Kafka e não no buffer é o que o limite poupou à memória do Telegraf.

**H3. Recuperação.** Depois do `start`, o buffer esvazia em segundos e o input da telemetria volta a ler. I1–I3 passam.

**Onde podemos estar errados:** o Telegraf pode contar o buffer de outra forma (por exemplo, por lote); as métricas internas são recolhidas a cada 10 s e podemos falhar o pico; o `max_undelivered_messages` conta mensagens do Kafka e não métricas (aqui é 1 para 1, porque cada mensagem JSON dá uma métrica).

## 2. Execução

*(preenchido depois de correr)*

## 3. Observações

*(preenchido depois de correr)*

## 4. Conclusão

*(preenchido depois de correr)*
