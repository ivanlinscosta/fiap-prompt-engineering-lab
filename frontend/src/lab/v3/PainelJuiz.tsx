// Lab 2 · Parte 2: as notas do grupo e do juiz, lado a lado, e a concordância.
import { labV3, useCarga } from '../api';
import { COR, Estado, Legenda, Painel, fmt } from '../ui';

const CRITERIOS = ['fidelidade', 'relevancia'] as const;
const L = 300;

/** Concordância exata contra a meta: uma barra por critério, com a linha da meta. */
function Medidor({ rotulo, valor, minimo }: { rotulo: string; valor: number; minimo: number }) {
  const ok = valor >= minimo;
  return (
    <div className="cartao">
      <span className="cartao__rotulo">Concordância · {rotulo}</span>
      <strong className={`cartao__valor ${ok ? 'ok' : 'alerta'}`}>
        {fmt(valor, 2)} {ok ? '✓' : '!'}
      </strong>
      <svg viewBox={`0 0 ${L} 22`} role="img" aria-label={`${rotulo}: ${fmt(valor, 2)} contra a meta ${fmt(minimo, 2)}`}>
        <rect x={0} y={6} width={L} height={10} rx={4} fill={COR.neutroEscuro} />
        <rect x={0} y={6} width={Math.max(4, valor * L)} height={10} rx={4} fill={COR.serie1} />
        <line x1={minimo * L} x2={minimo * L} y1={0} y2={22} stroke={COR.destaque} strokeWidth={2} />
      </svg>
      <span className="cartao__nota">
        notas iguais às do grupo · meta {fmt(minimo, 2)} (linha rosa)
      </span>
    </div>
  );
}

export function PainelJuiz() {
  const carga = useCarga(() => labV3.juiz(), []);
  return (
    <Painel
      titulo="Juiz: concorda com o grupo?"
      subtitulo={
        <>
          A amostra de <code>results/juiz_calibracao.json</code>: as notas que o grupo deu (sem olhar o juiz) e as do juiz, de 0
          a 2. Um juiz só entra na regressão com concordância de pelo menos 0,80.
        </>
      }
      acoes={
        <button type="button" className="btn btn--secundario" onClick={carga.recarregar}>
          Ler de novo
        </button>
      }
    >
      <Estado carga={carga}>
        {(j) => {
          if (!j.disponivel || !j.itens) {
            return (
              <>
                <p className="nota">Ainda não há calibração. No terminal, com o backend no ar e KB_BACKEND=hibrido:</p>
                <pre className="codigo-solto">
                  <code>{`python rodar_teste.py --versao v3
python juiz.py calibrar --amostra 10   # cria a amostra
# preencham nota_grupo em results/juiz_calibracao.json
python juiz.py calibrar --amostra 10   # o juiz julga e calcula a concordância`}</code>
                </pre>
                {j.llm === 'mock' && <div className="faixa faixa--todo">LLM_PROVIDER=mock: o juiz precisa de um LLM real.</div>}
              </>
            );
          }
          const julgado = j.itens.some((x) => x.nota_juiz);
          return (
            <>
              <p className="nota">
                Amostra de {j.itens.length} respostas de <code>{j.teste}</code> · temperatura do juiz {fmt(j.temperatura, 1)}.
              </p>
              {j.concordancia ? (
                <div className="cartoes">
                  {CRITERIOS.map((c) => (
                    <Medidor key={c} rotulo={c} valor={j.concordancia![c].exata} minimo={j.minimo} />
                  ))}
                </div>
              ) : (
                <div className="faixa faixa--todo">
                  {j.itens.every((x) => CRITERIOS.every((c) => x.nota_grupo[c] !== null))
                    ? 'Notas do grupo preenchidas. Rode python juiz.py calibrar de novo para o juiz julgar.'
                    : 'Amostra criada. Preencham nota_grupo (0, 1 ou 2) em results/juiz_calibracao.json, sem rodar o juiz antes.'}
                </div>
              )}
              <Legenda itens={[{ cor: COR.serie1, rotulo: 'concordância exata' }, { cor: COR.destaque, rotulo: 'meta' }]} />
              <table className="tabela tabela--compacta">
                <thead>
                  <tr>
                    <th>id</th>
                    <th>pergunta</th>
                    <th className="num" title="fidelidade: nota do grupo">fid. grupo</th>
                    <th className="num" title="fidelidade: nota do juiz">fid. juiz</th>
                    <th className="num" title="relevância: nota do grupo">rel. grupo</th>
                    <th className="num" title="relevância: nota do juiz">rel. juiz</th>
                  </tr>
                </thead>
                <tbody>
                  {j.itens.map((x) => {
                    const diverge = julgado && CRITERIOS.some((c) => x.nota_juiz && x.nota_grupo[c] !== x.nota_juiz[c]);
                    return (
                      <tr key={x.id} className={diverge ? 'linha--alerta' : undefined}>
                        <td>{x.id}</td>
                        <td className="celula-texto">
                          <details>
                            <summary>{x.pergunta}</summary>
                            <p className="ranking__texto">
                              <strong>Resposta do agente:</strong> {x.resposta}
                            </p>
                            {x.nota_juiz?.justificativa_fidelidade && (
                              <p className="ranking__texto">
                                <strong>Juiz · fidelidade:</strong> {x.nota_juiz.justificativa_fidelidade}
                              </p>
                            )}
                            {x.nota_juiz?.justificativa_relevancia && (
                              <p className="ranking__texto">
                                <strong>Juiz · relevância:</strong> {x.nota_juiz.justificativa_relevancia}
                              </p>
                            )}
                          </details>
                        </td>
                        <td className="num">{x.nota_grupo.fidelidade ?? '—'}</td>
                        <td className="num">{x.nota_juiz?.fidelidade ?? '—'}</td>
                        <td className="num">{x.nota_grupo.relevancia ?? '—'}</td>
                        <td className="num">{x.nota_juiz?.relevancia ?? '—'}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {diverge(j) && (
                <p className="nota">
                  Nas linhas destacadas, o juiz discorda do grupo. Abram a pergunta para ler a resposta e a justificativa do juiz, e ajustem a <strong>rubrica</strong> do{' '}
                  <code>juiz_v1.md</code>; as notas do grupo não mudam para concordar com o juiz.
                </p>
              )}
            </>
          );
        }}
      </Estado>
    </Painel>
  );
}

function diverge(j: { concordancia?: Record<string, { divergentes: number[] }> }) {
  return !!j.concordancia && Object.values(j.concordancia).some((c) => c.divergentes.length > 0);
}
