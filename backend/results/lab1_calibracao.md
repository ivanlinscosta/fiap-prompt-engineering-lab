# Lab 1 - Calibração da busca vetorial

## Grupo 06 - Quantum Knowledge Agent v2

### Configuração avaliada

- Banco vetorial: Qdrant local persistente
- Coleção: quantum_kb
- Modelo: intfloat/multilingual-e5-small
- Estratégia: structural
- Filtro: status = vigente
- Total de perguntas: 25
- Perguntas com resposta na base: 21
- Perguntas sem resposta na base: 4

### Resultados da calibração

| Top-k | Acertos | Hit@k |
|---|---:|---:|
| 1 | 19/21 | 90,48% |
| 3 | 21/21 | 100% |
| 5 | 21/21 | 100% |

### Decisão técnica

- KB_TOP_K=3
- KB_LIMIAR=0.84
- Limiar sugerido pela calibração: 0.847

O top-k igual a 3 foi escolhido porque recuperou os trechos
corretos em 100% das perguntas com resposta na base.
Aumentar para 5 não trouxe ganho de recuperação.

O limiar 0.84 foi adotado como valor próximo ao sugerido
pela calibração, privilegiando a recuperação de evidências.

O limiar isoladamente não garante a existência de uma
resposta. Por isso, o agente também deve avaliar se os
trechos recuperados sustentam a resposta e encaminhar
para atendimento humano quando necessário.

### Validação do filtro de vigência

Busca sobre o prazo de arrependimento:

| Configuração | Versão | Score | Prazo |
|---|---|---:|---|
| Sem filtro | v2.0 - substituída | 0.926 | 7 dias |
| Com filtro | v3.2 - vigente | 0.919 | 30 dias |

O filtro impede que a versão substituída seja utilizada,
mesmo quando possui maior similaridade semântica.

### Fonte das medições

- calibracao.json
- comparacao_chunking.json
- avaliacao_respostas.md
- Validação local realizada pelo Grupo 06.
