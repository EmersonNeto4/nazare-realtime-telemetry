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

## 2. Execução

*(a preencher depois de correr)*

## 3. Observações

*(a preencher depois de correr)*

## 4. Conclusão

*(a preencher depois de correr)*
