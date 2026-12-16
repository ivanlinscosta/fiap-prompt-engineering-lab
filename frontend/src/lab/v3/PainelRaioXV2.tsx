// Abertura da Aula 04: o agente v2 do grupo nas perguntas do jeito do cliente.
import { labV3, useCarga } from '../api';
import { COR, Estado, Painel, fmt, useDica } from '../ui';

const L = 720;
const ROTULO = 150;
const LINHA = 30;
const MAX = 11; // 1..10 e "fora do top-10"

export function PainelRaioXV2() {
  const carga = useCarga(() => labV3.raioX(), []);
  const dica = useDica();

  return (
    <Painel
      titulo="Raio-X do seu v2"
      subtitulo={
        <>
          O seu agente da Aula 03 (Qdrant, só vigentes) diante das perguntas que o cliente escreve de verdade: o{' '}
          <strong>nome exato</strong> de um status ou plano, a <strong>gíria</strong> e a <strong>conversa</strong> em volta da
          dúvida. É o <code>python raio_x.py --versao v2</code>.
        </>
      }
      acoes={
        <button type="button" className="btn btn--secundario" onClick={carga.recarregar}>
          Rodar de novo
        </button>
      }
    >
      <Estado carga={carga}>
        {(r) => {
          const sx = (p: number) => ROTULO + ((p - 0.5) / MAX) * (L - ROTULO - 20);
          const A = r.linhas.length * LINHA + 34;
          const erros = r.linhas.filter((l) => !l.acertou);
          return (
            <>
              <div className="cartoes">
                <div className="cartao">
                  <span className="cartao__rotulo">A busca do v2 achou o trecho certo</span>
                  <strong className={`cartao__valor ${erros.length ? 'alerta' : ''}`}>
                    {r.hit} de {r.total}
                  </strong>
                  <span className="cartao__nota">evidência no top-{r.k}, que é o que vai para o prompt</span>
                </div>
                <div className="cartao">
                  <span className="cartao__rotulo">Onde o v2 erra</span>
                  <strong className="cartao__valor">{[...new Set(erros.map((l) => l.armadilha))].join(', ') || 'nada'}</strong>
                  <span className="cartao__nota">os tipos de pergunta que o Lab 1 precisa resolver</span>
                </div>
              </div>

              <h3 className="lab-h3">Posição do trecho certo em cada pergunta</h3>
              <p className="nota">A faixa destacada é o top-{r.k}. Um ponto fora dela é um trecho certo que o agente nunca vê.</p>
              <div className="grafico">
                <svg viewBox={`0 0 ${L} ${A}`} role="img" aria-label="Posição da evidência por pergunta no v2">
                  <rect x={sx(0.5)} y={0} width={sx(r.k + 0.5) - sx(0.5)} height={A - 26} fill={COR.neutroEscuro} rx={4} />
                  <text x={sx(0.5) + 6} y={12} className="rotulo-svg">
                    top-{r.k}: vai para o prompt
                  </text>
                  {Array.from({ length: MAX }, (_, i) => i + 1).map((p) => (
                    <text key={p} x={sx(p)} y={A - 8} textAnchor="middle" className="eixo-svg">
                      {p === MAX ? 'fora' : p}
                    </text>
                  ))}
                  {r.linhas.map((l, i) => {
                    const y = 26 + i * LINHA;
                    const pos = l.posicao ?? MAX;
                    return (
                      <g
                        key={l.id}
                        onMouseMove={(e) =>
                          dica.mostrar(
                            e,
                            <>
                              <strong>
                                {l.id} · {l.armadilha}
                              </strong>{' '}
                              {l.pergunta}
                              <br />
                              trecho certo: {l.esperado} · {l.posicao ? `posição ${l.posicao}` : 'fora do top-10'}
                              <br />
                              1º lugar: {l.top[0]?.doc} · {l.top[0]?.secao} ({fmt(l.top[0]?.score ?? 0)})
                            </>,
                          )
                        }
                        onMouseLeave={dica.esconder}
                      >
                        <rect x={0} y={y - LINHA / 2} width={L} height={LINHA} fill="transparent" />
                        <text x={ROTULO - 10} y={y + 4} textAnchor="end" className="eixo-svg">
                          {l.id} · {l.armadilha}
                        </text>
                        <line x1={sx(1)} x2={sx(MAX)} y1={y} y2={y} stroke={COR.grade} />
                        <circle cx={sx(pos)} cy={y} r={7} fill={l.acertou ? COR.serie1 : COR.serie2} stroke="#141416" strokeWidth={2} />
                        <text x={sx(pos) + 12} y={y + 4} className="eixo-svg">
                          {l.acertou ? 'ok' : 'erra'}
                        </text>
                      </g>
                    );
                  })}
                </svg>
                {dica.elemento}
              </div>

              <table className="tabela">
                <caption>As perguntas do Raio-X e o 1º trecho que o v2 devolve</caption>
                <thead>
                  <tr>
                    <th>id</th>
                    <th>pergunta</th>
                    <th>armadilha</th>
                    <th>trecho certo</th>
                    <th>1º trecho do v2</th>
                  </tr>
                </thead>
                <tbody>
                  {r.linhas.map((l) => (
                    <tr key={l.id} className={l.acertou ? undefined : 'linha--alerta'}>
                      <td>{l.id}</td>
                      <td>{l.pergunta}</td>
                      <td>{l.armadilha}</td>
                      <td>
                        {l.esperado} · {l.posicao ? `posição ${l.posicao}` : 'fora do top-10'}
                      </td>
                      <td>
                        {l.top[0]?.doc} · {l.top[0]?.secao} <span className="mudo">({fmt(l.top[0]?.score ?? 0)})</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="nota">
                Os scores ficam todos perto de 0,85, certo ou errado. O embedding entende a ideia, mas dilui a palavra rara e se
                perde com gíria e conversa. O Lab 1 junta a busca por palavras (BM25), a fusão (RRF) e um reranker.
              </p>
            </>
          );
        }}
      </Estado>
    </Painel>
  );
}
