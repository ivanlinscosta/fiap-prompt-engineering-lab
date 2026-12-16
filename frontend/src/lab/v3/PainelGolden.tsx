// Lab 2 · Parte 1: o golden_v3.json, pergunta a pergunta.
import { labV3, useCarga } from '../api';
import { Estado, Painel } from '../ui';

const CLASSE: Record<string, string> = { pronta: 'ok', 'falta revisar': 'alerta', 'a fazer': 'mudo' };

export function PainelGolden({ atualizarProgresso }: { atualizarProgresso: () => void }) {
  const carga = useCarga(() => labV3.golden(), []);
  return (
    <Painel
      titulo="Golden set: o gabarito do v3"
      subtitulo={
        <>
          As perguntas do <code>golden_v3.json</code>, que medem o v2 e o v3 do mesmo jeito. "Pronta" é a que tem pergunta,
          gabarito e <code>revisado_por</code>, sem o <code>_todo</code>.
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
        {(g) => {
          const porTipo = g.itens.reduce<Record<string, number>>((acc, i) => {
            if (i.estado === 'pronta') acc[i.armadilha] = (acc[i.armadilha] ?? 0) + 1;
            return acc;
          }, {});
          return (
            <>
              {g.erro && (
                <div className="faixa faixa--erro" role="status">
                  <strong>O golden não carrega. </strong>
                  {g.erro}
                </div>
              )}
              <div className="cartoes">
                <div className="cartao">
                  <span className="cartao__rotulo">Perguntas prontas</span>
                  <strong className={`cartao__valor ${g.prontas < g.total ? 'alerta' : 'ok'}`}>
                    {g.prontas} de {g.total}
                  </strong>
                  <span className="cartao__nota">as do grupo: q14, q15 e q17 a q21</span>
                </div>
                <div className="cartao">
                  <span className="cartao__rotulo">Sem resposta (needs_human)</span>
                  <strong className="cartao__valor">
                    {g.itens.filter((i) => i.estado === 'pronta' && i.needs_human_esperado).length}
                  </strong>
                  <span className="cartao__nota">medem a abstenção: o agente sabe dizer "não encontrei"?</span>
                </div>
                <div className="cartao">
                  <span className="cartao__rotulo">Prontas por armadilha</span>
                  <strong className="cartao__valor cartao__valor--texto">
                    {Object.entries(porTipo)
                      .map(([k, v]) => `${k} ${v}`)
                      .join(' · ') || '—'}
                  </strong>
                </div>
              </div>
              <table className="tabela tabela--compacta">
                <thead>
                  <tr>
                    <th>id</th>
                    <th>estado</th>
                    <th>armadilha</th>
                    <th>pergunta e gabarito</th>
                    <th>revisado por</th>
                  </tr>
                </thead>
                <tbody>
                  {g.itens.map((i) => (
                    <tr key={i.id}>
                      <td>{i.id}</td>
                      <td className={CLASSE[i.estado]}>{i.estado}</td>
                      <td>{i.armadilha}</td>
                      <td className="celula-texto">
                        {i.pergunta || <span className="mudo">{i.todo.replace(/^TODO \[[^\]]+\]\s*/, '')}</span>}
                        {i.pergunta && (
                          <p className="ranking__texto">
                            {i.evidencia.doc ? `${i.evidencia.doc} · ${i.evidencia.secao} · v${i.evidencia.versao}` : 'sem resposta na base → needs_human'}
                            {i.fato_esperado.length > 0 && <> · esperado: {i.fato_esperado.join(', ')}</>}
                            {i.fato_proibido.length > 0 && <> · proibido: {i.fato_proibido.join(', ')}</>}
                          </p>
                        )}
                      </td>
                      <td>{i.revisado_por}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          );
        }}
      </Estado>
    </Painel>
  );
}
