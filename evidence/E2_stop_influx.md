# E2: InfluxDB parado 60 s a meio de uma bateria

Parte E do enunciado; guia de validação V7.2; issue #15; DDR D10 (e D11).

**Perturbação:** `docker compose stop influxdb3-core` cerca de 60 s depois de o simulador arrancar, e `docker compose start influxdb3-core` 60 s mais tarde.
**Bateria:** plataforma limpa (`down -v`, token novo, `up -d --build`), seed 12, 10 min, `--speedup 4`.

## 1. Hipótese (escrita antes de correr; ver a data do commit)

**H1. Nada se perde.** Enquanto o InfluxDB está parado, as escritas do `telegraf-ingest` falham (o nome `influxdb3-core` deixa de resolver, porque o contentor está parado). As métricas ficam no buffer do agente (`metric_buffer_limit = 50000`). O `kafka_consumer` só confirma uma mensagem ao Kafka depois de ela ser escrita; cada input pára de ler quando chega ao seu `max_undelivered_messages`, e o resto fica no Kafka (o lag do consumer group sobe). Quando o InfluxDB volta, o Telegraf escreve o buffer, confirma, retoma a leitura e o lag volta a 0. I1–I3 passam. Se houver reentregas, sobrescrevem-se (D9).

**H2. Previsão numérica.** Com `--speedup 4` chegam cerca de 64 leituras de telemetria por segundo (8 atletas × 2 Hz × 4), ou seja, cerca de 3840 em 60 s. O input da telemetria tem `max_undelivered_messages = 2000`, por isso o lag do group `nazare-ingest-telemetry` deve subir até cerca de 1800 mensagens e deixar de crescer no buffer. Os inputs com menos tráfego (boia, ride, leaderboard) ficam abaixo dos seus limites.

**H3. O motor não é afetado.** Não fala com o InfluxDB: continua a publicar, e o lag do group `scoring-engine` fica perto de 0. O `telegraf-edge` também não é afetado.

**H4. Alarmes (onde podemos estar errados).** Os triggers correm quando há escritas, por isso o atraso acumulado faz disparar os alarmes quando o InfluxDB volta, mais tarde. Os contadores do plugin vivem em memória (D11): uma sequência de FC metade antes e metade depois da paragem recomeça do zero, e o `hr_critical` pode não disparar. Também pode ser preciso descarregar os plugins outra vez ao arrancar.

## 2. Execução (2026-11-30, UTC)

Um script (`E2/e2_run.sh`) fez a linha temporal e registou, a cada ~8 s, o lag (offset confirmado vs fim do log) de cada consumer group (`kafka-consumer-groups.sh --describe --all-groups`). Saída completa em `E2_timeline.txt`.

| Hora | t | Ação |
|---|---|---|
| 23:33:56 | 0 s | `docker compose --profile run run --rm simulator --seed 12 --heat-minutes 10 --speedup 4` |
| 23:35:00 | +64 s | `docker compose stop influxdb3-core` (estado `exited` 1 s depois) |
| 23:35:56 | +120 s | `docker compose start influxdb3-core` (`healthy` às 23:36:02) |
| 23:37:26 | +210 s | simulador terminou (9708 mensagens); todos os groups do ingest com lag 0 |
| 23:38:26 | +270 s | `docker compose --profile tools run --rm verify --seed 12 --heat-minutes 10` |

Ficheiros: `E2_timeline.txt` (linha temporal e lags), `E2_telegraf.log` (avisos e erros do `telegraf-ingest`, retoma dos triggers, alertas do webhook), `E2_verify_seed12.txt`, `E2/e2_run.sh` (o script) e `E2/a05_queda.txt` (quando aconteceu a queda do `a05`, ver H4).

## 3. Observações

**Telegraf durante a paragem** (`E2_telegraf.log`): 27 escritas falhadas, uma por `flush_interval` (2 s), de 23:35:02 a 23:35:54, todas com
`dial tcp: lookup influxdb3-core on 127.0.0.11:53: no such host` (o DNS do Docker deixa de responder pelo contentor parado). Depois do `start`, dois avisos `did not complete within its flush interval` (o atraso a ser escrito) e mais nenhum erro. Nenhum aviso de métricas descartadas.

**Lag dos consumer groups** (extrato de `E2_timeline.txt`):

| Hora | telemetria | janelas | boia | late | leaderboard | ride | platform | motor |
|---|---|---|---|---|---|---|---|---|
| 23:34:52 (antes) | 119 | 0 | 1 | 0 | 0 | 0 | 0 | 463 |
| 23:35:11 | 675 | 8 | 8 | 1 | 3 | 1 | 5 | 697 |
| 23:35:30 | 1801 | 32 | 23 | 3 | 11 | 4 | 15 | 375 |
| 23:35:48 (fim da paragem) | **2954** | 48 | 38 | 7 | 23 | 9 | 20 | 667 |
| 23:36:03 (7 s depois do start) | 136 | 0 | 2 | 0 | 0 | 0 | 0 | 648 |
| 23:37:17 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

- Durante a paragem, o offset confirmado de **todos** os groups do ingest ficou parado: o lag cresceu ao ritmo da produção. Na telemetria, de 87 para 2954 em ~46 s, ou seja, ~62 mensagens/s (a previsão era ~64/s).
- 7 s depois do `start`, o lag voltou aos valores normais (~100, o que cabe em 2 s de flush).
- O lag do motor oscilou entre 331 e 750 antes, durante e depois da paragem, sem tendência, e foi a 0 no fim da bateria.
- O group `ingest-platform` também acumulou (até 20): o `telegraf-edge` continuou a publicar no Kafka; só a escrita no InfluxDB parou.

**Alarmes:** os triggers retomaram sozinhos 3 s depois do `start` (`Starting writes process`), sem descarregar os plugins. Os 5 alertas da bateria chegaram todos às **23:36:01**, num só lote: 2 × `hr_critical` (`a05`), 1 × `signal_lost` (`a03`, `count 0`) e 2 × `hs_advisory` (`b01`).

**verify** (`E2_verify_seed12.txt`): K1–K4, I1–I3 e A1–A3 `[PASS]`; `I1 9510 rows, expected 9510`; `I2 window sum 9483 + late 27 = 9510`. (G1 em aviso: este ramo ainda não tem o dashboard do PR #35.)

## 4. Conclusão

| Hipótese | Resultado |
|---|---|
| **H1** nada se perde | **Confirmada.** As escritas falharam durante ~56 s, nada foi confirmado ao Kafka, e depois do `start` o Telegraf escreveu o atraso e confirmou. I1–I3 passam: 9510 linhas, sem perdas nem linhas a mais (uma reentrega sobrescreve-se, D9). |
| **H2** o lag da telemetria fica perto de 1800 | **Refutada, e a razão é instrutiva.** O lag subiu até 2954 e só parou quando o InfluxDB voltou. O lag mede *offset confirmado* vs fim do log, e o offset confirmado fica parado enquanto nada é escrito: conta tanto o que ainda está no Kafka como o que o Telegraf já leu e tem no buffer sem confirmar. O limite `max_undelivered_messages = 2000` existe (limita o que o input lê sem confirmar, e com ele a memória), mas não se vê no lag. Para o ver seria preciso a posição de leitura do consumidor ou as métricas internas do `telegraf-ingest`, que não recolhemos. O ritmo de crescimento (~62/s) confirma a parte de que nada foi confirmado. |
| **H3** o motor não é afetado | **Confirmada, com uma correção à previsão.** O lag do motor não cresceu com a paragem. Mas não fica "perto de 0": oscila entre algumas centenas porque o motor confirma o *low-water* (o menor offset ainda preso numa janela aberta, D6), e só vai a 0 quando a última janela fecha. O intervalo sai das contas: a janela aberta mais antiga começa entre 20 s (acabou de fechar uma) e 50 s (30 s de janela + 20 s de allowed lateness) de evento antes da watermark. A ×4 são 5 a 12,5 s reais, e a ~62–64 mensagens/s dá **~310 a ~800** mensagens. Observámos **331 a 750**: o low-water bate com o desenho. |
| **H4** alarmes atrasados; contadores em memória | **Confirmada em parte.** Os alarmes dispararam todos, mas só quando o atraso foi escrito (23:36:01). Para a equipa de segurança, uma paragem do InfluxDB atrasa os alertas tanto quanto dura. Os plugins não tiveram de ser descarregados outra vez. Nenhuma sequência de FC ficou dividida pela paragem: a queda do `a05` (24 leituras > 185 bpm na fase `wipeout`) aconteceu aos 366–378 s de evento, ou seja, foi enviada por volta das 23:35:37–23:35:40, a meio da paragem (que cobriu ~216 a ~440 s de evento). Foi toda escrita depois do `start`, de seguida, e deu os 2 alertas esperados (10.ª e 20.ª leituras; prova em `E2/a05_queda.txt`, com o simulador em modo `jsonl`). Por isso o efeito dos contadores em memória não foi observado: a hipótese de D11 fica por confirmar. |

**O que o Telegraf fez com as métricas e com os acks do Kafka:** guardou as métricas no buffer do agente e tentou escrevê-las a cada 2 s; como nenhuma escrita teve sucesso, não confirmou nenhum offset ao Kafka. Segundo a documentação do `kafka_consumer`, cada input deixa de ler quando chega ao seu `max_undelivered_messages` e o Kafka guarda o resto; isso não se vê no lag (H2) e foi medido por dentro do Telegraf no PR #37. Quando o InfluxDB voltou, o Telegraf escreveu o buffer, confirmou os offsets e retomou a leitura onde estava (D10). É a entrega *at-least-once*: a garantia de não perder vem de só confirmar depois de escrever, e a de não duplicar vem da identidade dos pontos no InfluxDB (D9).
