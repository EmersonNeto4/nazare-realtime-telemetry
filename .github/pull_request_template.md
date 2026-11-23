## Resumo
<!-- 2–4 frases: o que este PR faz e porquê. Quem nunca viu o código tem de perceber. -->

Closes #

## O que mudou
<!-- Lista curta por ficheiro/componente. Para lógica não trivial, explicar a ideia (um exemplo ou um diagrama ASCII ajuda). -->
-

## Como foi testado
<!-- Comandos exatos e resultado. Ex.: "py -m unittest discover -s tests -v → 13/13 OK"; "verify --seed 11 → K1–K4, I1–I3 PASS". -->
-

## O que o revisor deve olhar com atenção
<!-- Pontos delicados, dúvidas, decisões discutíveis. -->
-

## Decisões e relatório
- [ ] Decisões novas registadas em `DECISIONS.md` (número: #)
- [ ] Rascunho atualizado em `report/relatorio.tex` (DDR: D)
- [ ] Evidência guardada em `evidence/` (se aplicável)

## Checklist
- [ ] Sem segredos (`token.env`, `secrets/admin-token.json`, `apiv3_…`)
- [ ] `.sh` com LF; nada alterado em `simulator/`, `scripts/verify/`, `scripts/make_token.py`, `main.py`
- [ ] Testes do motor passam (se o PR toca em `scoring_engine/`)
- [ ] `docker compose up -d --build` duas vezes seguidas sem erro (se o PR toca na plataforma)
