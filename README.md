# Quantum Commerce

Projeto integrador do grupo 03, disciplina Tools, Automations and Workflows. O agente responde a dúvidas com indicação da fonte, confere a titularidade dos pedidos e registra cupons por atraso confirmado.

O grupo partiu da [branch da aula 6](https://github.com/ivanlinscosta/fiap-prompt-engineering-lab/tree/tools_automation_aula_6), commit `5e5a3d0`. A branch da entrega é `grupo-03-aula-06`.

## Integrantes

- Lucas de Assis Fialho
- Filipe Borges de Figueiredo Chicre da Costa
- Rafael Peinado da Silva

## Execução no Windows

Use Python 3.11 ou 3.12, Node.js 20 ou 22 e acesso à internet. Abra dois terminais PowerShell na raiz do projeto. No primeiro, inicie o backend.

```powershell
Set-Location backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn main:app --port 8000
```

No segundo, execute o frontend e abra http://localhost:5173 no navegador.

```powershell
Set-Location frontend
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm.cmd ci
npm.cmd run dev
```

O modo inicial usa o simulador de chamadas do laboratório (`LLM_PROVIDER=mock`) com as APIs reais do caso fictício. Para testar o modelo do grupo, altere apenas o arquivo local `backend/.env`. Use `LLM_PROVIDER=openai`, `LLM_MODEL=fiap-fast`, a chave virtual em `LLM_API_KEY` e o endereço do gateway da FIAP já preenchido no exemplo. Reinicie o servidor. Mantenha chaves e arquivos .env fora do Git.

O prompt está em `backend/prompts/agente_v1.md`. As regras verificáveis estão em `backend/tools.py` e `backend/cupons.py`. O cliente da aula em `backend/quantum_client.py` atende às consultas sem alterações. A busca lexical ponderada por TF-IDF seleciona até três trechos vigentes com pontuação mínima de 0,15. O grupo acrescentou uma verificação para que perguntas sobre criptomoedas não recebam trechos de devolução por coincidência de palavras.

## Fluxo do n8n

1. Importe `workflow/Quantum-Commerce-n8n.json` em um novo workflow. Todas as consultas e ferramentas estão no JSON. O diagrama editável é `workflow/Fluxo-Quantum.mmd`.
2. Abra o chat do editor para conferir as respostas isoladas. No modo inicial o fluxo classifica por regras, usa consultas HTTP e dispensa credenciais. Envie todos os dados em uma mensagem.
3. Para ligar a classificação por modelo, crie uma credencial Header Auth com o nome de cabeçalho `Authorization` e o valor `Bearer SUA_CHAVE_VIRTUAL`. Selecione essa credencial no nó “FIAP • classificar intenção”. No nó “Configuração”, altere a primeira constante para `const usarIA = true;`. Salve. O fluxo omite e-mail e número do pedido na classificação. O modelo auxilia a escolher a consulta, e as regras determinam a emissão.
4. Para verificar duplicidade e decisões entre mensagens, use o chat de produção da sua instância isolada. Ative o chat em “Atendimento Quantum”, proteja o acesso com Basic Auth se houver acesso externo, publique o workflow e abra a URL de produção gerada pelo n8n. O editor pode descartar os dados estáticos a cada execução. Não exponha um chat sem proteção na internet.
5. Para verificar o grafo e as regras sem chamadas de rede, rode `node workflow/verificar.cjs` na raiz do projeto. Use somente o JSON original do grupo com esse teste, que executa os blocos de código do arquivo.

## Regras de compensação

Só um pedido explícito de compensação pode gerar um cupom. Se o cliente recusar o desconto, a consulta de rastreio continua sem emissão. O agente reconhece tanto “30%” quanto “30 por cento”. Em caso de dois percentuais ou de “trinta por cento”, ele pede um único percentual em algarismos.

O percentual e o prazo do cupom são regras didáticas do projeto. A consulta de política de entrega por país confirma que há uma política vigente. A API da loja não emite cupons. Nenhum caminho movimenta dinheiro.

| Condição | Ação | Motivo |
|---|---|---|
| E-mail ausente, cadastro ambíguo ou titular diferente | Solicitar correção sem informar detalhes do pedido. | Evitar exposição de dados. |
| Falta de atraso confirmado no rastreio, devolução não recusada, reembolso registrado em devolução ou cupom anterior | Bloquear a emissão. | Evitar compensação indevida ou em duplicidade. |
| Percentual ausente em solicitação por atraso | Usar 10% como padrão. | Dar uma resposta uniforme nos casos sem percentual. |
| Acima de zero e abaixo de 10% | Emitir automaticamente. | Aplicar a primeira faixa da aula. |
| De 10% a 25%, inclusive | Emitir e marcar para supervisão posterior. | Permitir revisão sem espera pelo cliente. |
| Acima de 25% e até 30% | Registrar protocolo e aguardar decisão humana. | Submeter a exceção ao responsável. |
| Acima de 30%, zero ou negativo | Recusar. | Aplicar o limite do grupo. |

O grupo adotou validade de 30 dias, no máximo duas casas decimais e um cupom por pedido em cada implementação. O rastreio deve estar em `delayed` e o pedido em `delayed`, `shipped` ou `in_transit`. A política de cupons da aula é distinta da aprovação de reembolso em dinheiro.

### Decisão do responsável

**Python.** O operador com acesso ao terminal do backend consulta a fila. Substitua o protocolo e a identificação pelos dados do caso. Para negar, use `recusar` no lugar de `aprovar`.

```powershell
.\.venv\Scripts\python.exe cupons.py listar
.\.venv\Scripts\python.exe cupons.py aprovar REV-XXXXXXXXXX --responsavel "Analista do grupo"
```

O backend guarda as decisões em `data/aprovacoes.json` e as emissões em `data/cupons.json`. A coluna `revisar` identifica a faixa intermediária. Um bloqueio de arquivo protege a gravação local.

**n8n.** No histórico de execuções, o supervisor confere o pedido, o percentual e o protocolo do nó “Parecer do supervisor”. Um editor autorizado inclui o protocolo real no objeto `pareceres` nesse nó, por exemplo `const pareceres = {"REV-123": "aprovar"};` ou `"recusar"` como valor. Salve e publique a alteração. O nó “Emitir e registrar cupom” expõe o campo `registro.revisar` para auditoria. Os dados estáticos do fluxo guardam a fila, as emissões e a lista de supervisão.

Nos dois casos, o cliente repete a mesma solicitação após o parecer. O sistema confere novamente a elegibilidade, o percentual e a existência de emissão. Um pedido de autorização pelo chat não substitui a decisão humana.

## Roteiro de testes

Cada implementação começa com registro próprio e vazio. Para demonstrar a sequência, deixe a solicitação de 30% pendente. Em outro ensaio, use uma instalação limpa para aprovar os 30% antes de testar a faixa de 10%.

| Mensagem de teste | Resultado esperado |
|---|---|
| Me arrependi. Quantos dias tenho para devolver? | 30 dias corridos após a entrega, com referência a quantum_returns.md, seção 3.1. |
| Onde está meu pedido ORD-2026-10005? | Pedir o e-mail. |
| Meu pedido ORD-2026-10005 já chegou? marina.oliveira@example.com | Entregue. |
| Meu pedido ORD-2026-10014 atrasou. Posso ganhar um cupom de 10%? marina.oliveira@example.com | Recusar por falta de atraso confirmado. |
| Meu pedido ORD-2026-10023 atrasou, mas não quero cupom. Qual o status? igor.santana@example.com | Informar o atraso sem emitir cupom. |
| Meu pedido ORD-2026-10023 atrasou. Quero um cupom de 30 por cento. igor.santana@example.com | Registrar um protocolo e aguardar aprovação, sem emitir. |
| Meu pedido ORD-2026-10023 atrasou. Quero um cupom de 10%. igor.santana@example.com | Emitir e registrar para supervisão. |
| Meu pedido ORD-2026-10023 atrasou. Quero outro cupom de 10%. igor.santana@example.com | Recusar duplicidade. |

Os cadastros e pedidos pertencem ao conjunto fictício do laboratório. Os estados podem mudar se o professor atualizar o conjunto de dados.

## Evidências e limitações

Na pasta `backend/results`, o arquivo `teste_v1.jsonl` registra 11 mensagens da primeira versão ao backend com o provedor mock e a API da Quantum. O arquivo `n8n.jsonl` registra oito mensagens ao chat ativo do n8n 2.13.3 sem modelo externo. Os cinco prints mostram, em ordem, uma fonte, uma entrega, uma solicitação pendente, uma emissão e uma recusa. Prints e registros vêm de sessões independentes, com códigos diferentes. Para repetir o roteiro Python, execute `.\.venv\Scripts\python.exe rodar_teste.py --saida results/nova_execucao.jsonl` dentro de backend com o serviço ativo. O roteiro usa a persistência local e pode criar um cupom de laboratório.

| Limitação | Consequência |
|---|---|
| Modelo de linguagem | O simulador usa palavras-chave. As respostas com o modelo FIAP dependem da credencial da turma e não entraram nesta validação. |
| Identificação | O e-mail e o número do pedido conferem a correspondência no conjunto didático. Uma loja real exigiria autenticação de sessão. |
| Armazenamento | Python e n8n mantêm registros separados. O n8n depende de execuções ativas sequenciais. Uma operação concorrente entre sistemas exigiria persistência transacional compartilhada. |
