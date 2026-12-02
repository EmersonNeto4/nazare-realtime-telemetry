# E4: a mesma bateria publicada duas vezes

Parte E do enunciado (experiência à nossa escolha: "publish the heat twice" é um dos exemplos); issue #16; DDR D9 e D11 (e D5, do motor).

**Porquê esta experiência.** A entrega *at-least-once* quer dizer que a mesma mensagem pode chegar mais de uma vez: um produtor que repete o envio depois de um erro, um operador que volta a correr uma carga. A E2 e a E2b mostraram que o Telegraf não perde nada porque reescreve o que não confirmou; esta experiência leva isso ao extremo e pergunta **onde é que a plataforma é idempotente e onde não é**, de ponta a ponta: no motor (janelas, late, leaderboard), no InfluxDB (identidade dos pontos) e nos alarmes (contadores do plugin). É uma perturbação diferente da E2: nada é parado, a entrada é duplicada na origem.

**Método.** Plataforma limpa; seed 12, 10 min, `--speedup 4`. O simulador corre **duas vezes com o mesmo `--t0`**, para que as duas cópias sejam iguais mensagem a mensagem (mesmos `ts`, chaves e valores; sem `--t0`, cada corrida começaria numa hora diferente e seria outra heat). A cópia 2 só começa depois de a cópia 1 estar toda processada (90 s de espera e um `verify`). Antes e depois da cópia 2 tira-se uma fotografia: mensagens em cada tópico do Kafka, linhas de cada tabela no InfluxDB, alertas no webhook por alarme, estatísticas e `RestartCount` do motor. No fim, `verify` outra vez. Script: `E4/e4_run.sh`. As previsões dos alarmes saem de `E4/e4_predict.py`, que aplica a regra do plugin às mensagens do próprio simulador (modo `jsonl`).

## 1. Hipótese (escrita antes de correr; ver a data do commit)

Valores de referência da seed 12 (da E2, a mesma heat): 9510 leituras únicas + 28 duplicados = 9538 mensagens de telemetria; 27 late; 141 leituras da boia; alertas `hr_critical` para `a05` (fase `wipeout`, 24 leituras > 185 bpm), `signal_lost` para `a03` e `hs_advisory` para `b01`.

**H1. O motor é idempotente.** O motor continua a correr (não reinicia), por isso guarda as janelas fechadas e a máscara das leituras que contou em cada uma (D5). Na cópia 2:
- cada leitura que foi contada na cópia 1 dá `dup` (a janela está fechada e o seu bit está marcado); as 27 que foram `late` voltam a dar `late`, com a mesma chave `atleta|ts`;
- nenhuma janela nova é publicada (as janelas já estão fechadas): o tópico `nazare.metrics.window` não cresce;
- o leaderboard não muda (o `heat_start` volta a registar os mesmos atletas e as notas são revisões já aplicadas): o tópico `nazare.leaderboard` não cresce;
- nas estatísticas do motor: `ok` não muda; `late` + `dup` sobem exatamente 9538 (todas as mensagens de telemetria da cópia 2), com `late` a subir ~27 e `dup` ~9511 (9483 contadas + 28 duplicados).

**H2. O InfluxDB fica igual.** Um ponto é identificado por medição + tags + timestamp; a cópia 2 reescreve os mesmos pontos com os mesmos valores (D9):
- `athlete_telemetry` fica em 9510 linhas, `buoy_conditions` em 141, `ride_score` igual;
- `athlete_window` e `leaderboard` não recebem nada (H1); `late_event` recebe as 27 de novo e fica em 27 linhas;
- ao contrário de um replay depois de um restart do motor (E1), aqui o leaderboard **não** ganha linhas a mais, porque o motor não volta a publicar.

**H3. O `verify` passa nas duas vezes.** Depois da cópia 1 e depois da cópia 2: K1–K4 e I1–I3 `[PASS]`, com as mesmas linhas de detalhe (K3: 27 late; I1: 9510 linhas). O `verify` usa o `t0` do primeiro `heat_start` e o último valor de cada chave, e as contas são feitas contra as leituras únicas do cenário, não contra o que está no Kafka.

**H4. Os alarmes NÃO são idempotentes (a parte onde esperamos que a idempotência acabe).** Os triggers correm a cada escrita, mesmo que reescreva um ponto igual, e os contadores ficam na memória do servidor entre as duas cópias ("consecutivas" é pela ordem de escrita, D11). Previsão de `E4/e4_predict.py`:

| alarme | cópia 1 | cópia 2 | porquê |
|---|---|---|---|
| `hr_critical` (`a05`, `wipeout`) | 2 alertas: "ultima 194.3" e "ultima 192.8" (10.ª e 20.ª leituras) | **mais 2**, mas com **"ultima 193.2" e "ultima 191.0"** (6.ª e 16.ª leituras) | a cópia 1 deixa o contador em 4 (24 − 20); a cópia 2 continua dali |
| `hs_advisory` (`b01`) | 2 alertas: "ultima 10.19 m" e "ultima 10.09 m" | **mais 2**, iguais | o contador da boia voltou a 0 antes do fim da cópia 1 |
| `signal_lost` (`a03`) | 1 alerta (`count 0`) | **nenhum** | vigia `athlete_window`, que só recebe o que o motor publica, e o motor não publica nada (H1) |

Webhook: 5 alertas depois da cópia 1, **9** depois da cópia 2. Os alarmes sobre dados em bruto repetem-se; o alarme sobre dados derivados fica protegido pela deduplicação do motor.

**Onde podemos estar errados:**
- o motor pode tratar o segundo `heat_start` como uma heat nova e voltar a publicar o leaderboard ou janelas (H1, H2);
- o InfluxDB pode não correr os triggers quando a escrita só repete pontos que já existem (H4: nesse caso 5 alertas, e não 9);
- o Telegraf pode escrever as leituras do `a05` noutra ordem, ou o contador pode ser posto a 0 por outra leitura da mesma série, e os valores "ultima" da cópia 2 mudam;
- o `verify` pode ler algo que a cópia 2 altera e que não previmos (H3).

## 2. Execução (2026-12-01, UTC)

Hipótese confirmada no commit `8b28c0b` (20:25:09). Plataforma limpa (`down -v`, `up -d --build`, os 3 jobs `exit 0`), depois `bash evidence/E4/e4_run.sh` (`E4_timeline.txt`):

| Hora | Ação |
|---|---|
| 20:25:54 | cópia 1: `simulator --seed 12 --heat-minutes 10 --speedup 4 --t0 1796156790000` |
| 20:29:12 | cópia 1 terminou (9708 mensagens); espera de 90 s |
| 20:30:42 | `verify` depois da cópia 1; fotografia "after copy 1" |
| 20:30:53 | cópia 2: o mesmo comando, o mesmo `--t0` |
| 20:34:08 | cópia 2 terminou (9708 mensagens); espera de 90 s; fotografia "after copy 2" |
| 20:35:45 | `verify` depois da cópia 2 |

No fim, `docker compose down -v`. Ficheiros: `E4_timeline.txt`, `E4_snapshot.txt` (as duas fotografias), `E4_verify_copy1.txt` e `E4_verify_copy2.txt` (sem as linhas de build da imagem do `verify`), `E4_webhook.txt` (os alertas com a hora de chegada), `E4_engine.log` (estatísticas do motor a cada 30 s), `E4/e4_predict_seed12.txt` (a saída do modelo).

## 3. Observações

As duas fotografias (`E4_snapshot.txt`):

| | depois da cópia 1 | depois da cópia 2 | diferença |
|---|---|---|---|
| Kafka `athlete.telemetry` | 9538 | 19076 | +9538 (a cópia inteira) |
| Kafka `buoy.conditions` / `ride.events` / `heat.control` | 141 / 27 / 2 | 282 / 54 / 4 | o dobro |
| Kafka `metrics.window` (publicado pelo motor) | 160 | 160 | **0** |
| Kafka `telemetry.late` (publicado pelo motor) | 27 | 54 | +27 (as mesmas chaves) |
| Kafka `leaderboard` (publicado pelo motor) | 82 | 82 | **0** |
| InfluxDB `athlete_telemetry` | 9510 | 9510 | 0 |
| InfluxDB `buoy_conditions` / `ride_score` | 141 / 24 | 141 / 24 | 0 |
| InfluxDB `athlete_window` (linhas / soma de `count`) | 160 / 9483 | 160 / 9483 | 0 |
| InfluxDB `late_event` | 27 | 27 | 0 |
| InfluxDB `leaderboard` | 82 | 82 | **0** |
| motor `ok` / `late` / `dup` | 9483 / 27 / 28 | 9483 / 54 / 9539 | 0 / +27 / +9511 |
| motor `ride_applied` / `ride_ignored` | 26 / 1 | 26 / 28 | 0 / +27 |
| motor `RestartCount` | 0 | 0 | |
| alertas no webhook | 5 | 9 | +4 |

Alertas (`E4_webhook.txt`), com a hora de chegada:

| Hora | Alarme | Texto | Cópia |
|---|---|---|---|
| 20:27:38 | `signal_lost` | `a03`, count 0 | 1 |
| 20:27:50 / 20:27:52 | `hr_critical` | `a05`, **ultima 194.3** / **ultima 192.8** | 1 |
| 20:27:54 / 20:27:58 | `hs_advisory` | `b01`, ultima 10.19 m / 10.09 m | 1 |
| 20:32:46 / 20:32:48 | `hr_critical` | `a05`, **ultima 193.2** / **ultima 191.0** | 2 |
| 20:32:50 / 20:32:54 | `hs_advisory` | `b01`, ultima 10.19 m / 10.09 m | 2 |

`verify` depois da cópia 1 e depois da cópia 2: as **mesmas** linhas, K1–K4, I1–I3 e A1–A3 `[PASS]`, exit code 0 (K3: 27 late; I1: 9510 linhas). G1 em aviso porque este ramo ainda não tem o dashboard (PR #35).

## 4. Conclusão

| Hipótese | Resultado |
|---|---|
| **H1** o motor é idempotente | **Confirmada.** A cópia 2 deu `dup` +9511 e `late` +27 (exatamente as 9538 mensagens), `ok` +0; nenhuma janela e nenhuma linha de leaderboard publicadas; as 27 notas foram todas ignoradas (`ride_ignored` +27), porque são revisões já aplicadas. O motor não reiniciou. |
| **H2** o InfluxDB fica igual | **Confirmada.** Todas as tabelas com as mesmas contagens. As 9538 + 141 + 27 mensagens reescritas caíram em pontos que já existiam (mesma medição, tags e timestamp). O leaderboard ficou em 82 linhas: sem replay do motor não há linhas a mais (ao contrário do que esperamos na E1). |
| **H3** o `verify` passa nas duas vezes | **Confirmada**, com as mesmas linhas de detalhe. |
| **H4** os alarmes não são idempotentes | **Confirmada, com os valores exatos do modelo.** `hr_critical` e `hs_advisory` dispararam outra vez (5 → 9 alertas). Os dois `hr_critical` da cópia 2 trazem "ultima 193.2" e "ultima 191.0", a 6.ª e a 16.ª leituras da queda, e não a 10.ª e a 20.ª: o contador continuou do 4 em que a cópia 1 o deixou. O `signal_lost` não repetiu, porque o motor não publicou janelas novas. |

**O que isto mostra.** A idempotência da plataforma está em dois sítios, por razões diferentes: no **motor**, porque se lembra das janelas fechadas e das leituras que contou (estado, D5); no **InfluxDB**, porque um ponto é a sua identidade (medição + tags + timestamp) e reescrevê-lo não cria outro (D9). Os **alarmes** não são idempotentes: um trigger *data-write* reage a cada escrita, mesmo que repita um ponto igual, e "consecutivas" quer dizer "pela ordem de escrita" (D11). Uma carga repetida, um replay ou uma reentrega dão alertas a dobrar à equipa de segurança, mesmo com os dados certos. Os alarmes sobre dados derivados pelo motor (`signal_lost`, sobre `athlete_window`) ficam protegidos pela deduplicação do motor; os que vigiam os dados em bruto (`hr_critical`, `hs_advisory`) não.

A E4 confirma também, de passagem, uma parte do D11 que ficou por ver na E2: os contadores ficam na memória do servidor entre escritas, e a cópia 2 começou do 4 deixado pela cópia 1. O que acontece a esses contadores num **reinício** do InfluxDB continua por confirmar (Limitações).
