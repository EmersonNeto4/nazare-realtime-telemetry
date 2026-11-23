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
