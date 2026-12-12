# Guia de estudo do `main.py`

Para os dois, para preparar a defesa. Não faz parte do relatório. O código está em [`scoring_engine/main.py`](../scoring_engine/main.py), que foi fornecido e não se altera.

**A ideia numa frase:** o motor guarda tudo em memória e pode morrer a qualquer momento. Por isso publica primeiro, confirma depois e, quando volta, reconstrói o estado a partir do Kafka.

## Mapa

```
ARRANQUE                                  CICLO (enquanto running)
 1. liga-se ao Kafka                       poll    lê até 500 mensagens
 2. lê as janelas já fechadas              handle  trata-as e envia os resultados
 3. escolhe as partições (assign)          idle    vê que partições estão caladas
 4. decide de onde recomeça cada uma       flush   espera que o Kafka confirme os resultados
 5. regista os 5 relógios                  commit  confirma os offsets de que já não precisa
```

| Bloco | Linhas | O que faz | DDR |
|---|---|---|---|
| 1. Configuração e ligação | 27–70 | variáveis de ambiente; repete a ligação até o Kafka responder | D13 |
| 2. Arranque e recuperação | 73–88, 103–132 | recupera as janelas fechadas e escolhe de onde recomeça | D5, D6, D7 |
| 3. Ciclo e *idle* | 134–149 | lê, trata, envia e deteta partições caladas | D4 |
| 4. Flush e commit | 91–100, 151–154 | publica e só depois confirma | D6 |
| 5. Paragem | 46–51, 155–165 | acaba a volta em que está e sai | D6 |

## De onde recomeça cada tópico

| Tópico | Recomeça | Porquê |
|---|---|---|
| telemetria | no offset confirmado | o que está para trás já está nas janelas publicadas |
| boia | no offset confirmado | é só um relógio |
| notas | no início | a versão de cada onda só existia em memória |
| controlo | no início | diz quais são os atletas e quando acaba a bateria |

Sem offset confirmado (primeiro arranque), a telemetria e a boia também começam no início.

## O offset que se confirma

Não é o último lido. É o mais antigo de que o motor ainda precisa (*low-water*):

```
offset:   ... 99 │ 100   101   102   103 │ 104 ...
janela:          │  B     A     B     B  │
                 ▲                       ▲
          confirma 100              já leu até aqui
```

A janela B está aberta, só em memória. A janela A já foi publicada. Depois de um crash relê-se a partir do 100: as leituras da B dão `ok`, e a da A dá `dup`, porque a máscara recuperada diz que já conta.

## Perguntas e respostas

**1. O motor arranca e o Kafka ainda não responde. E se responde, mas o tópico não existe?**
Tenta ligar-se de 5 em 5 segundos até conseguir (`connect`). Se o tópico não existir, espera cerca de 1 minuto e levanta um `RuntimeError` (`partitions`); o Docker reinicia-o.

**2. Porque é que o tópico das janelas é lido antes da telemetria?**
Para ter as máscaras das janelas fechadas antes de reler telemetria. Sem elas, uma leitura já contada contava outra vez.

**3. Porque é que as notas são relidas do início e a telemetria não?**
O resultado da telemetria está nas janelas publicadas. As notas não têm isso: o tópico do leaderboard só guarda o total por atleta, e para aplicar uma revisão é precisa a versão de cada onda, que só estava em memória. São poucas, e o merge pelo máximo torna a repetição inofensiva.

**4. Como é que o motor sabe que uma partição está calada e não só atrasada?**
Precisa das duas condições: já leu tudo o que há nela **e** não chega nada há 2 s. Só com o silêncio, uma partição com mensagens por ler podia ser dada como calada, e as suas leituras acabavam em `late`.

**5. Porque não se confirma o offset até onde já se leu?**
Porque uma leitura já lida pode estar numa janela aberta, que só existe em memória. Se o motor morresse, essa leitura não voltava a ser lida e perdia-se.

**6. O motor morre entre o flush e o commit. O que acontece?**
Os resultados já estão no Kafka, mas os offsets não, e a entrada é relida. É aqui que nasce o duplicado. Não estraga nada: as leituras de janelas publicadas dão `dup`, e o que sair repetido tem a mesma chave e o mesmo valor, por isso sobrepõe-se. Ao contrário (commit antes do flush) perdiam-se resultados.

**7. Qual é a diferença entre `stop` e `kill`? Algum perde dados?**
O `stop` deixa acabar a volta (se demorar mais de 10 s, o Docker mata-o); o `kill` mata logo. Os dois perdem a **memória**, e nenhum perde **dados**: o que não foi publicado também não foi confirmado, e relê-se do Kafka. Depois de qualquer um é preciso `docker compose start scoring-engine`, porque o `unless-stopped` só reinicia o que foi abaixo sozinho.

**8. O que acontecia com dois motores ao mesmo tempo?**
O `main.py` usa `assign()`, que não reparte as partições. Os dois liam tudo, publicavam a dobrar e escreviam por cima dos commits um do outro. O `container_name` fixo faz o Compose recusar um segundo.

**9. O professor mata o motor a meio da bateria. Quantas leituras se perderam?**
Nenhuma, desde que o motor volte. Prova-se com o `verify`: contadas + late = enviadas (K4 e I2). Na [E1](../evidence/E1.md): 4312 antes + 5171 depois = 9483, e 9483 + 27 `late` = 9510. Confirmar também que o motor está de pé (`docker compose ps scoring-engine`) e que o lag voltou a 0: o `verify` só olha para o resultado final.

## Erros fáceis de cometer na defesa

- **"O `kill` perde dados."** Perde memória. Os dados continuam no Kafka, depois do offset confirmado.
- **"As notas não estão em memória."** É ao contrário: só estão em memória, e por isso são relidas.
- **"O motor relê a telemetria toda."** Só a partir do offset confirmado. Tudo, só no primeiro arranque ou se pusermos os offsets a zero (a E3).
