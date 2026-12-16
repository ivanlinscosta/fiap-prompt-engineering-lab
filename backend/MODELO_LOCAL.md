# Agente e juiz com modelo local

O provedor `local` usa a API de chat do llama.cpp em `127.0.0.1:8091`. Nesta máquina, o servidor e os pesos ficam em `~/.cache/quantum`. O binário é o llama.cpp b13358 para Linux x64 e o modelo é [Qwen2.5-1.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), salvo como `qwen.gguf`.

Para reiniciar o modelo nesta máquina, rode em um terminal separado e mantenha o processo ativo.

```sh
cd ~/.cache/quantum
./llama-b13358/llama-server -m qwen.gguf -a qwen2.5-1.5b --host 127.0.0.1 --port 8091 -c 4096 -np 1 -t 3 -tb 4
```

Na pasta backend, use `LLM_PROVIDER=local` e `LLM_MODEL=qwen2.5-1.5b` no arquivo .env e reinicie a API. A execução em CPU pode levar mais de um minuto por resposta. Evite executar o teste e o juiz ao mesmo tempo.

## Avaliação sem ver as notas do juiz

1. No Agente v3, abra Juiz. Expanda cada pergunta, leia a resposta e os trechos citados. Consulte a rubrica em `prompts/juiz_v1.md`.
2. Preencha as duas notas por resposta, baixe o JSON e salve em `backend/results/juiz_calibracao.json`. Preserve uma cópia das notas humanas antes de ajustar a rubrica.
3. Na pasta backend, com o modelo ativo, rode `.venv/bin/python juiz.py calibrar --amostra 10`. Clique em Ler de novo no painel.
4. Confira se a concordância exata alcança 0,80 em cada critério. A geração de JSON válido não demonstra a qualidade do julgamento. Inspecione as divergências antes de usar o juiz na regressão.

A amostra recupera as seções vigentes das fontes citadas. Uma resposta sem fontes aparece sem trechos. O mesmo modelo pequeno gera e avalia as respostas, o que pode favorecer seus próprios erros.
