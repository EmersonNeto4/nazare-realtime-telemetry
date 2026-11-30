# E2: InfluxDB parado 60 s a meio de uma bateria

Parte E do enunciado; guia de validação V7.2; issue #15; DDR D10 (e D11).

**Perturbação:** `docker compose stop influxdb3-core` cerca de 60 s depois de o simulador arrancar, e `docker compose start influxdb3-core` 60 s mais tarde.
**Bateria:** plataforma limpa (`down -v`, token novo, `up -d --build`), seed 12, 10 min, `--speedup 4`.

## 1. Hipótese (escrita antes de correr; ver a data do commit)

**H1. Nada se perde.** Enquanto o InfluxDB está parado, as escritas do `telegraf-ingest` falham (o nome `influxdb3-core` deixa de resolver, porque o contentor está parado). As métricas ficam no buffer do agente (`metric_buffer_limit = 50000`). O `kafka_consumer` só confirma uma mensagem ao Kafka depois de ela ser escrita; cada input pára de ler quando chega ao seu `max_undelivered_messages`, e o resto fica no Kafka (o lag do consumer group sobe). Quando o InfluxDB volta, o Telegraf escreve o buffer, confirma, retoma a leitura e o lag volta a 0. I1–I3 passam. Se houver reentregas, sobrescrevem-se (D9).

**H2. Previsão numérica.** Com `--speedup 4` chegam cerca de 64 leituras de telemetria por segundo (8 atletas × 2 Hz × 4), ou seja, cerca de 3840 em 60 s. O input da telemetria tem `max_undelivered_messages = 2000`, por isso o lag do group `nazare-ingest-telemetry` deve subir até cerca de 1800 mensagens e deixar de crescer no buffer. Os inputs com menos tráfego (boia, ride, leaderboard) ficam abaixo dos seus limites.

**H3. O motor não é afetado.** Não fala com o InfluxDB: continua a publicar, e o lag do group `scoring-engine` fica perto de 0. O `telegraf-edge` também não é afetado.

**H4. Alarmes (onde podemos estar errados).** Os triggers correm quando há escritas, por isso o atraso acumulado faz disparar os alarmes quando o InfluxDB volta, mais tarde. Os contadores do plugin vivem em memória (D11): uma sequência de FC metade antes e metade depois da paragem recomeça do zero, e o `hr_critical` pode não disparar. Também pode ser preciso descarregar os plugins outra vez ao arrancar.

## 2. Execução

*(preenchido depois de correr)*

## 3. Observações

*(preenchido depois de correr)*

## 4. Conclusão

*(preenchido depois de correr)*
