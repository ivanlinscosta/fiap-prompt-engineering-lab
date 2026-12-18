# Lab 1 · Calibração de top-k e limiar (grupo 01)

Coleção `quantum_kb`, filtro `status = vigente`, modelo `intfloat/multilingual-e5-small`,
`perguntas_teste_v2.json` (21 com resposta e 4 sem resposta, já com a q14 e a q15 do grupo).

| Momento | Corte | Hit@1 | Hit@3 | Hit@5 | Limiar | Com resposta abaixo | Sem resposta acima | KB_TOP_K |
|---|---|---|---|---|---|---|---|---|
| Fim do Lab 1 | secao | 16/21 | 21/21 | 21/21 | 0,854 | 0 | 3 de 4 | 3 |
| Fim do Lab 2 (final) | structural | 21/21 | 21/21 | 21/21 | 0,850 | 0 | 3 de 4 | 3 |

- **KB_TOP_K=3.** No corte por seção, o Hit@k só chega a 21/21 em k=3. No structural, já chega em
  k=1, mas mantivemos 3 porque a regra 11 do prompt (pergunta ambígua) precisa de trechos de duas
  seções, e o custo é pequeno (317 tokens por pergunta).
- **KB_LIMIAR=0,850.** É o maior limiar que não deixa nenhuma pergunta com resposta para trás: os
  acertos mais fracos ficaram em 0,854 (g02 e g06). Com 0,87 cairiam 5 acertos e as mesmas 3 sem
  resposta continuariam acima.
- **O limiar não separa os grupos.** q09 (Japão, 0,893), q10 (roubo, 0,887) e q15 (prazo da
  conferência, 0,887) ficam acima de qualquer corte útil; só a q08 (criptomoeda, 0,847) é segurada
  pelo limiar. As outras dependem do prompt (regras 9 e 10), e a q09 escapou (ver
  `avaliacao_respostas.md`).

Saídas completas: `calibracao_lab1_secao.txt` (Lab 1) e `calibracao.json` (final).
