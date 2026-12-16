// Lab 1 · Parte 4: o KB_LIMIAR na escala do reranker (um logit, que pode ser negativo).
import { useEffect, useState } from 'react';
import { labV3, useCarga } from '../api';
import { COR, Estado, Legenda, Painel, fmt, useDica } from '../ui';

const L = 720;
const A = 150;
const M = { esq: 20, dir: 20 };
const Y = { com: 52, sem: 92 };

export function PainelLimiarV3() {
  const [pedido, setPedido] = useState(true); // calcula ao abrir a aba (alguns segundos)
  const carga = useCarga(() => labV3.calibracao(), [], pedido);
  const [limiar, setLimiar] = useState<number | null>(null);
  const dica = useDica();

  useEffect(() => {
    if (carga.dados && limiar === null) setLimiar(carga.dados.limiar_sugerido ?? carga.dados.limiar_atual);
  }, [carga.dados, limiar]);

  return (
    <Painel
      titulo="Limiar na escala do reranker"
      subtitulo={
        <>
          Com <code>KB_BACKEND=hibrido</code>, o <code>agent.py</code> compara o <code>KB_LIMIAR</code> com o score do reranker:
          um <strong>logit</strong>, que não vai de 0 a 1 e pode ser negativo. É o <code>python calibrar.py --score rerank</code>
          , interativo. Calcular grava <code>results/calibracao_rerank.json</code>.
        </>
      }
      acoes={
        <button type="button" className="btn btn--primario" onClick={() => (pedido ? carga.recarregar() : setPedido(true))}>
          {carga.carregando ? 'Calculando...' : pedido ? 'Recalcular' : 'Calcular'}
        </button>
      }
    >
      {!pedido && (
        <p className="nota">
          Roda o reranker em todas as perguntas da Aula 03 e do grupo (alguns segundos). Precisa das Partes 1 a 3 prontas.
        </p>
      )}
      {pedido && (
        <Estado carga={carga}>
          {(c) => {
            const t = limiar ?? c.limiar_atual;
            const com = c.itens.filter((i) => i.tem_resposta);
            const sem = c.itens.filter((i) => !i.tem_resposta);
            const todos = c.itens.map((i) => i.score).concat([t, 0]);
            const lo = Math.floor(Math.min(...todos)) - 0.5;
            const hi = Math.ceil(Math.max(...todos)) + 0.5;
            const sx = (s: number) => M.esq + ((s - lo) / (hi - lo)) * (L - M.esq - M.dir);
            const abaixo = com.filter((i) => i.score < t);
            const acima = sem.filter((i) => i.score >= t);
            const atualForaDaEscala = c.limiar_atual >= 0.5 && c.limiar_atual <= 1;
            return (
              <>
                {atualForaDaEscala && (
                  <div className="faixa faixa--todo" role="status">
                    <strong>O KB_LIMIAR do .env ({fmt(c.limiar_atual, 2)}) é da escala do cosseno.</strong> Na escala do reranker,
                    ele deixa de fora {com.filter((i) => i.score < c.limiar_atual).length} de {com.length} perguntas com resposta.
                  </div>
                )}
                <div className="cartoes">
                  <div className="cartao">
                    <span className="cartao__rotulo">Limiar</span>
                    <strong className="cartao__valor">{fmt(t, 2)}</strong>
                    <span className="cartao__nota">
                      sugerido {c.limiar_sugerido === null ? '—' : fmt(c.limiar_sugerido, 2)} · .env {fmt(c.limiar_atual, 2)}
                    </span>
                  </div>
                  <div className="cartao">
                    <span className="cartao__rotulo">Com resposta abaixo do limiar</span>
                    <strong className={`cartao__valor ${abaixo.length ? 'alerta' : ''}`}>
                      {abaixo.length} de {com.length}
                    </strong>
                    <span className="cartao__nota">viram needs_human sem precisar</span>
                  </div>
                  <div className="cartao">
                    <span className="cartao__rotulo">Sem resposta acima do limiar</span>
                    <strong className={`cartao__valor ${acima.length ? 'alerta' : ''}`}>
                      {acima.length} de {sem.length}
                    </strong>
                    <span className="cartao__nota">vão ao LLM; a regra do prompt segura</span>
                  </div>
                  <div className="cartao">
                    <span className="cartao__rotulo">Hit@1 · Hit@3 · Hit@5</span>
                    <strong className="cartao__valor">
                      {c.hits['1']} · {c.hits['3']} · {c.hits['5']}
                    </strong>
                    <span className="cartao__nota">
                      de {c.com_resposta}, depois do reranker sobre {c.candidatos} candidatos
                    </span>
                  </div>
                </div>

                <label className="campo campo--largo deslizante">
                  <span>Arraste o limiar</span>
                  <input
                    type="range"
                    min={lo}
                    max={hi}
                    step={0.05}
                    value={t}
                    onChange={(e) => setLimiar(Number(e.target.value))}
                    aria-valuetext={fmt(t, 2)}
                  />
                </label>

                <Legenda
                  itens={[
                    { cor: COR.serie1, rotulo: `com resposta (${com.length})` },
                    { cor: COR.serie2, rotulo: `sem resposta (${sem.length})` },
                  ]}
                />
                <div className="grafico">
                  <svg viewBox={`0 0 ${L} ${A}`} role="img" aria-label="Score do reranker do 1º trecho por pergunta">
                    {Array.from({ length: Math.floor(hi) - Math.ceil(lo) + 1 }, (_, i) => Math.ceil(lo) + i)
                      .filter((v) => v % 2 === 0)
                      .map((v) => (
                        <g key={v}>
                          <line x1={sx(v)} x2={sx(v)} y1={30} y2={A - 26} stroke={v === 0 ? COR.neutro : COR.grade} strokeDasharray={v === 0 ? '4 3' : undefined} />
                          <text x={sx(v)} y={A - 8} textAnchor="middle" className="eixo-svg">
                            {v}
                          </text>
                        </g>
                      ))}
                    <text x={M.esq} y={Y.com + 4} className="eixo-svg">
                      com
                    </text>
                    <text x={M.esq} y={Y.sem + 4} className="eixo-svg">
                      sem
                    </text>
                    <line x1={sx(t)} x2={sx(t)} y1={18} y2={A - 26} stroke={COR.destaque} strokeWidth={2} />
                    <text x={sx(t) + 4} y={16} className="rotulo-svg">
                      limiar {fmt(t, 2)}
                    </text>
                    {c.itens.map((i, n) => {
                      const y = (i.tem_resposta ? Y.com : Y.sem) + ((n % 3) - 1) * 7;
                      return (
                        <g
                          key={i.id}
                          onMouseMove={(e) =>
                            dica.mostrar(
                              e,
                              <>
                                <strong>
                                  {i.id} · {fmt(i.score, 2)}
                                </strong>{' '}
                                {i.pergunta}
                                <br />
                                1º trecho: {i.top1}
                                {i.tem_resposta && ` · trecho certo ${i.posicao ? `na posição ${i.posicao}` : 'fora do top-5'}`}
                              </>,
                            )
                          }
                          onMouseLeave={dica.esconder}
                        >
                          <circle cx={sx(i.score)} cy={y} r={12} fill="transparent" />
                          <circle cx={sx(i.score)} cy={y} r={6} fill={i.tem_resposta ? COR.serie1 : COR.serie2} stroke="#141416" strokeWidth={2} />
                        </g>
                      );
                    })}
                  </svg>
                  {dica.elemento}
                </div>
                <p className="nota">
                  A linha tracejada é o zero: trechos certos com score negativo são normais nessa escala. Escolham o limiar, ponham
                  no <code>.env</code> com <code>KB_BACKEND=hibrido</code> e reiniciem o uvicorn.
                </p>
              </>
            );
          }}
        </Estado>
      )}
    </Painel>
  );
}
