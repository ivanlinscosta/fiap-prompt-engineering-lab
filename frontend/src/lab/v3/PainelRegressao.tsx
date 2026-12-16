// Lab 2 · Partes 3 e 4: regressão v2 × v3 e os números do placar.
import { type MetricasVersao, type Regressao, labV3, useCarga } from '../api';
import { Estado, Painel, fmt } from '../ui';

interface Linha {
  rotulo: string;
  v2: string;
  v3: string;
  delta?: number | null;
  tolerancia?: number;
  melhor?: 'maior' | 'menor';
  fonte: string;
}

function linhasDoPlacar(r: Regressao): Linha[] {
  const b = r.base;
  const n = r.nova;
  const comp = r.comparacao?.resultados ?? [];
  const v2b = comp.find((x) => x.estrategia === 'v2');
  const v3b = comp.find((x) => x.estrategia === 'hibrido_rerank') ?? comp.find((x) => x.estrategia === 'hibrido');
  const num = (m: MetricasVersao | null, f: (m: MetricasVersao) => number | null | undefined, casas: number) => {
    const v = m ? f(m) : null;
    return v === null || v === undefined ? '—' : fmt(v, casas);
  };
  const d = r.resultado?.deltas ?? {};
  return [
    { rotulo: 'Hit@3 da busca', v2: v2b ? fmt(v2b.hit3_evidencia, 2) : '—', v3: v3b ? `${fmt(v3b.hit3_evidencia, 2)} (${v3b.estrategia})` : '—', fonte: 'comparacao_v3.json' },
    { rotulo: 'MRR da busca', v2: v2b ? fmt(v2b.mrr) : '—', v3: v3b ? fmt(v3b.mrr) : '—', fonte: 'comparacao_v3.json' },
    {
      rotulo: 'Respostas certas',
      v2: b ? `${b.respostas_certas} de ${b.total}` : '—',
      v3: n ? `${n.respostas_certas} de ${n.total}` : '—',
      fonte: 'metricas_v*.json',
    },
    { rotulo: 'Correção', v2: num(b, (m) => m.correcao, 3), v3: num(n, (m) => m.correcao, 3), delta: d.correcao, tolerancia: r.tolerancias.correcao, melhor: 'maior', fonte: 'metricas_v*.json' },
    { rotulo: 'Fidelidade média (juiz)', v2: num(b, (m) => m.fidelidade, 3), v3: num(n, (m) => m.fidelidade, 3), delta: d.fidelidade, tolerancia: r.tolerancias.fidelidade, melhor: 'maior', fonte: 'juiz.py avaliar' },
    { rotulo: 'Abstenção certa', v2: b?.abstencao_certa ?? '—', v3: n?.abstencao_certa ?? '—', fonte: 'metricas_v*.json' },
    { rotulo: 'Tokens de contexto por pergunta', v2: v2b ? String(v2b.tokens_por_pergunta) : '—', v3: v3b ? String(v3b.tokens_por_pergunta) : '—', fonte: 'comparacao_v3.json' },
    { rotulo: 'Latência p95 do /api/chat', v2: b?.latencia_p95_ms ? `${b.latencia_p95_ms} ms` : '—', v3: n?.latencia_p95_ms ? `${n.latencia_p95_ms} ms` : '—', fonte: 'metricas_v*.json' },
  ];
}

export function PainelRegressao({ atualizarProgresso }: { atualizarProgresso: () => void }) {
  const carga = useCarga(() => labV3.regressao(), []);
  return (
    <Painel
      titulo="Regressão e placar v2 × v3"
      subtitulo={
        <>
          O veredito do <code>regressao.py</code> sobre <code>results/metricas_v2.json</code> e <code>metricas_v3.json</code>,
          medidos no mesmo golden, e os números que vão para o <code>results/placar_v3.md</code>.
        </>
      }
      acoes={
        <button type="button" className="btn btn--secundario" onClick={() => {
          carga.recarregar();
          atualizarProgresso();
        }}>
          Ler de novo
        </button>
      }
    >
      <Estado carga={carga}>
        {(r) => {
          const linhas = linhasDoPlacar(r);
          const ids = Object.keys(r.nova?.por_pergunta ?? r.base?.por_pergunta ?? {});
          return (
            <>
              {!r.base || !r.nova ? (
                <div className="faixa faixa--todo" role="status">
                  <strong>Faltam as métricas {[!r.base && 'do v2', !r.nova && 'do v3'].filter(Boolean).join(' e ')}. </strong>
                  Rode <code>avaliar_respostas.py --versao ... --salvar results/metricas_v2.json</code> (e v3), com os testes no
                  golden.
                </div>
              ) : r.erro ? (
                <div className={`faixa ${r.erro.includes('Aula 04') ? 'faixa--todo' : 'faixa--erro'}`} role="status">
                  <strong>{r.erro.includes('Aula 04') ? 'Ainda é TODO. ' : 'Erro. '}</strong>
                  {r.erro}
                </div>
              ) : (
                r.resultado && (
                  <div className={`veredito ${r.resultado.bloqueia ? 'veredito--bloqueado' : 'veredito--liberado'}`} role="status">
                    <strong>{r.resultado.bloqueia ? '✕ BLOQUEADO' : '✓ LIBERADO'}</strong>
                    <span>
                      {r.resultado.bloqueia
                        ? r.resultado.motivos.join(' · ')
                        : 'o v3 não piorou além das tolerâncias e não trouxe fato proibido'}
                    </span>
                    <span className="mudo">código de saída {r.resultado.bloqueia ? 1 : 0}</span>
                  </div>
                )
              )}

              {r.resultado && r.resultado.deltas.fidelidade == null && (
                <p className="nota">Veredito parcial. A fidelidade ainda não entrou na comparação. Calibre o juiz e avalie as duas versões para incluir esse critério.</p>
              )}

              <table className="tabela">
                <caption>Placar · copie para results/placar_v3.md {r.placar ? '(decisão já registrada ✓)' : ''}</caption>
                <thead>
                  <tr>
                    <th>métrica</th>
                    <th className="num">v2</th>
                    <th className="num">v3</th>
                    <th className="num">variação</th>
                    <th>de onde vem</th>
                  </tr>
                </thead>
                <tbody>
                  {linhas.map((l) => {
                    const ruim = l.delta !== undefined && l.delta !== null && l.tolerancia !== undefined && l.delta < -l.tolerancia;
                    return (
                      <tr key={l.rotulo}>
                        <td>{l.rotulo}</td>
                        <td className="num">{l.v2}</td>
                        <td className="num">{l.v3}</td>
                        <td className={`num ${ruim ? 'critico' : ''}`}>
                          {l.delta === undefined ? '' : l.delta === null ? '—' : `${l.delta >= 0 ? '+' : ''}${fmt(l.delta, 3)}`}
                          {l.tolerancia !== undefined && <span className="mudo"> (tol. −{fmt(l.tolerancia, 2)})</span>}
                        </td>
                        <td className="mudo">{l.fonte}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>

              {ids.length > 0 && (
                <>
                  <h3 className="lab-h3">Pergunta a pergunta</h3>
                  <div className="grade-perguntas" role="table" aria-label="Resposta certa por pergunta no v2 e no v3">
                    {ids.map((id) => {
                      const a = r.base?.por_pergunta[id];
                      const b = r.nova?.por_pergunta[id];
                      const piorou = r.resultado?.pioraram.includes(id);
                      const proibido = b?.fato_proibido;
                      return (
                        <div
                          key={id}
                          role="row"
                          className={`grade-perguntas__item ${piorou ? 'grade-perguntas__item--piorou' : ''} ${proibido ? 'grade-perguntas__item--proibido' : ''}`}
                          title={`${id} · v2: ${a?.categoria ?? '—'} · v3: ${b?.categoria ?? '—'}`}
                        >
                          <strong>{id}</strong>
                          <span>v2 {a ? (a.ok ? '✓' : '✕') : '—'}</span>
                          <span>v3 {b ? (b.ok ? '✓' : '✕') : '—'}</span>
                          {piorou && <span className="alerta">piorou</span>}
                          {proibido && <span className="critico">fato proibido</span>}
                        </div>
                      );
                    })}
                  </div>
                  <p className="nota">
                    ✓ resposta certa pelo gabarito, ✕ errada. Cada pergunta que piorou vai para o placar com a camada que falhou:
                    busca, reranker, prompt ou integração.
                  </p>
                </>
              )}
            </>
          );
        }}
      </Estado>
    </Painel>
  );
}
