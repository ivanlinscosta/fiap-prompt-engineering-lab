// Lab 1 · Parte 4: v2 × bm25 × hibrido × hibrido_rerank, com Hit@3, MRR e tempo.
import { useState } from 'react';
import { type ComparacaoV3, ErroLab, type LinhaV3, labV3, useCarga } from '../api';
import { COR, CaixaErro, Estado, Painel, fmt, useDica } from '../ui';

const METRICAS: { chave: keyof LinhaV3; titulo: string; melhor: string; casas: number; sufixo?: string }[] = [
  { chave: 'hit3_evidencia', titulo: 'Hit@3', melhor: 'maior é melhor', casas: 2 },
  { chave: 'mrr', titulo: 'MRR', melhor: 'maior é melhor', casas: 3 },
  { chave: 'ms_por_pergunta', titulo: 'Tempo da busca', melhor: 'menor é melhor', casas: 1, sufixo: ' ms' },
];

const ROTULO = 120;
const L = 260;
const LINHA = 22;

/** Uma métrica, uma barra por estratégia. Uma cor só: as estratégias já têm o nome no eixo. */
function Barras({ linhas, metrica }: { linhas: LinhaV3[]; metrica: (typeof METRICAS)[number] }) {
  const dica = useDica();
  const valores = linhas.map((l) => l[metrica.chave] as number);
  const max = Math.max(1e-9, ...valores);
  const A = linhas.length * (LINHA + 8) + 4;
  return (
    <div className="multiplo">
      <h4>
        {metrica.titulo} <span className="mudo">· {metrica.melhor}</span>
      </h4>
      <div className="grafico">
        <svg viewBox={`0 0 ${ROTULO + L + 70} ${A}`} role="img" aria-label={metrica.titulo}>
          {linhas.map((l, i) => {
            const v = l[metrica.chave] as number;
            const w = Math.max(v > 0 ? 3 : 0, (v / max) * L);
            const y = 4 + i * (LINHA + 8);
            return (
              <g
                key={l.estrategia}
                onMouseMove={(e) =>
                  dica.mostrar(
                    e,
                    <>
                      <strong>{l.estrategia}</strong> · {metrica.titulo}: {fmt(v, metrica.casas)}
                      {metrica.sufixo}
                    </>,
                  )
                }
                onMouseLeave={dica.esconder}
              >
                <rect x={0} y={y} width={ROTULO + L + 70} height={LINHA} fill="transparent" />
                <text x={ROTULO - 8} y={y + LINHA - 7} textAnchor="end" className="eixo-svg">
                  {l.estrategia}
                </text>
                {w > 0 && <rect x={ROTULO} y={y} width={w} height={LINHA} rx={4} fill={COR.serie1} />}
                <text x={ROTULO + w + 6} y={y + LINHA - 7} className="eixo-svg">
                  {fmt(v, metrica.casas)}
                  {metrica.sufixo}
                </text>
              </g>
            );
          })}
        </svg>
        {dica.elemento}
      </div>
    </div>
  );
}

function celula(pos: number | null) {
  if (!pos) return { texto: '—', classe: 'critico' };
  return { texto: String(pos), classe: pos <= 3 ? '' : 'alerta' };
}

export function PainelComparacaoV3({ onComparado }: { onComparado: () => void }) {
  const carga = useCarga(() => labV3.comparacao(), []);
  const [rodando, setRodando] = useState(false);
  const [erro, setErro] = useState<ErroLab | null>(null);
  const [novo, setNovo] = useState<ComparacaoV3 | null>(null);

  const rodar = () => {
    setRodando(true);
    setErro(null);
    labV3
      .comparar()
      .then((d) => {
        setNovo(d);
        onComparado();
      })
      .catch((e: unknown) => setErro(e instanceof ErroLab ? e : new ErroLab(String(e), null)))
      .finally(() => setRodando(false));
  };

  return (
    <Painel
      titulo="Comparação: o v2 contra as buscas do v3"
      subtitulo={
        <>
          As mesmas perguntas (as da Aula 03, as do grupo e as do Raio-X) nas quatro buscas. É o{' '}
          <code>python comparar.py --v3</code>, que grava <code>results/comparacao_v3.md</code>.
        </>
      }
      acoes={
        <button type="button" className="btn btn--primario" onClick={rodar} disabled={rodando}>
          {rodando ? 'Comparando...' : 'Rodar comparação'}
        </button>
      }
    >
      {erro && <CaixaErro erro={erro} />}
      <Estado carga={carga}>
        {(c0) => {
          const c = novo ?? c0;
          if (!c.disponivel || !c.resultados) {
            return (
              <p className="nota">
                Ainda não há comparação. Complete <code>comparar.buscadores_v3()</code> (Lab 1 · Parte 4) e clique em "Rodar
                comparação".
              </p>
            );
          }
          const rs = c.resultados;
          const v2 = rs.find((r) => r.estrategia === 'v2');
          const melhor = [...rs].sort((a, b) => b.mrr - a.mrr)[0];
          const perguntas = rs[0].perguntas.filter((p) => p.tem_resposta);
          return (
            <>
              <p className="nota">
                Gerado em {c.gerado_em} · coleção <code>{c.colecao}</code> · {c.candidatos} candidatos para o reranker.
              </p>
              <div className="cartoes">
                {v2 && (
                  <div className="cartao">
                    <span className="cartao__rotulo">v2 (a linha de base)</span>
                    <strong className="cartao__valor">
                      {fmt(v2.hit3_evidencia, 2)} · {fmt(v2.mrr)}
                    </strong>
                    <span className="cartao__nota">Hit@3 · MRR</span>
                  </div>
                )}
                <div className="cartao">
                  <span className="cartao__rotulo">Maior MRR</span>
                  <strong className="cartao__valor">{melhor.estrategia}</strong>
                  <span className="cartao__nota">
                    MRR {fmt(melhor.mrr)} · Hit@3 {fmt(melhor.hit3_evidencia, 2)} · {fmt(melhor.ms_por_pergunta, 1)} ms
                  </span>
                </div>
              </div>
              <div className="multiplos multiplos--3">
                {METRICAS.map((m) => (
                  <Barras key={m.chave} linhas={rs} metrica={m} />
                ))}
              </div>

              <table className="tabela tabela--compacta">
                <caption>
                  Posição do trecho certo em cada pergunta · <span className="alerta">fora do top-3</span> ·{' '}
                  <span className="critico">— fora do top-10</span>
                </caption>
                <thead>
                  <tr>
                    <th>pergunta</th>
                    <th>armadilha</th>
                    {rs.map((r) => (
                      <th key={r.estrategia} className="num">
                        {r.estrategia}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {perguntas.map((p) => (
                    <tr key={p.id}>
                      <td>{p.id}</td>
                      <td>{p.armadilha}</td>
                      {rs.map((r) => {
                        const x = celula(r.perguntas.find((q) => q.id === p.id)?.posicao_evidencia ?? null);
                        return (
                          <td key={r.estrategia} className={`num ${x.classe}`}>
                            {x.texto}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="nota">
                Leiam a tabela, não só a média: o reranker pode subir o MRR e, ao mesmo tempo, derrubar uma pergunta que a
                híbrida acertava. A escolha vai para o README, com os números.
              </p>
            </>
          );
        }}
      </Estado>
    </Painel>
  );
}
