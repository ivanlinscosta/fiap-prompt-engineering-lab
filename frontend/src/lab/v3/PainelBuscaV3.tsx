// Lab 1 · Partes 1 a 3: a mesma pergunta nas quatro buscas, lado a lado.
import { useEffect, useState } from 'react';
import { type BuscaV3, ErroLab, type ItemV3, labV3, useCarga } from '../api';
import { CaixaErro, Painel, fmt } from '../ui';

const EXPLICA: Record<string, string> = {
  v2: 'cosseno do embedding (Aula 03)',
  bm25: 'score BM25: palavras em comum, sem escala',
  hibrido: 'RRF: soma de 1/(60 + posição) nas duas listas',
  hibrido_rerank: 'logit do cross-encoder: pode ser negativo',
};

function chaveItem(t: ItemV3) {
  return `${t.doc}|${t.versao}|${t.secao}|${t.posicao}`;
}

function Extra({ coluna, item, hibrida }: { coluna: string; item: ItemV3; hibrida: ItemV3[] }) {
  if (coluna === 'hibrido' && item.posicoes) {
    const p = item.posicoes;
    return (
      <span className="mudo">
        BM25 {p.bm25 ?? '—'} · vetor {p.vetor ?? '—'}
      </span>
    );
  }
  if (coluna === 'hibrido_rerank') {
    const antes = hibrida.findIndex((h) => chaveItem(h) === chaveItem(item));
    return <span className="mudo">na híbrida: {antes >= 0 ? `${antes + 1}º` : '—'}</span>;
  }
  return null;
}

export function PainelBuscaV3() {
  const atalhos = useCarga(() => labV3.perguntas(), []);
  const [pergunta, setPergunta] = useState('o pedido tá pending faz tempo');
  const [esperado, setEsperado] = useState<string | null>('quantum_shipping.md · 2.2');
  const [resultado, setResultado] = useState<BuscaV3 | null>(null);
  const [erro, setErro] = useState<ErroLab | null>(null);
  const [buscando, setBuscando] = useState(false);

  const buscar = (texto = pergunta) => {
    setBuscando(true);
    setErro(null);
    labV3
      .busca(texto)
      .then(setResultado)
      .catch((e: unknown) => setErro(e instanceof ErroLab ? e : new ErroLab(String(e), null)))
      .finally(() => setBuscando(false));
  };

  useEffect(() => buscar(), []); // eslint-disable-line react-hooks/exhaustive-deps

  const hibrida = resultado?.colunas.find((c) => c.nome === 'hibrido')?.itens ?? [];

  // Ajuste do grupo-01 (fora do enunciado; manter num merge futuro): as colunas compartilham as mesmas
  // linhas da grade (CSS subgrid, ver .colunas--alinhadas no lab.css). Assim o 1º lugar de cada busca
  // fica na mesma altura que o 1º das outras, e o 2º com o 2º, mesmo quando um item tem uma linha extra
  // (ex.: "BM25 1 · vetor 3") ou o título de uma coluna quebra em duas linhas.
  // linhas = título + explicação + o maior ranking entre as colunas (aviso de erro ou lista vazia = 1).
  const linhas =
    2 + Math.max(1, ...(resultado?.colunas ?? []).map((c) => (c.erro ? 1 : Math.max(1, c.itens.length))));

  return (
    <Painel
      titulo="Busca: as quatro estratégias lado a lado"
      subtitulo={
        <>
          A mesma pergunta no v2, no BM25 (Parte 1), na híbrida com RRF (Parte 2) e na híbrida reordenada pelo reranker (Parte
          3). Cada coluna roda o código do grupo: uma etapa em TODO aparece como aviso só na coluna dela.
        </>
      }
    >
      <div className="atalhos" aria-label="Perguntas do Raio-X">
        {atalhos.dados?.map((a) => (
          <button
            key={a.id}
            type="button"
            className={`chip ${pergunta === a.pergunta ? 'chip--ativo' : ''}`}
            onClick={() => {
              setPergunta(a.pergunta);
              setEsperado(a.esperado);
              buscar(a.pergunta);
            }}
            title={`${a.armadilha} · trecho certo: ${a.esperado}`}
          >
            {a.id} · {a.armadilha}
          </button>
        ))}
      </div>
      <form
        className="formulario"
        onSubmit={(e) => {
          e.preventDefault();
          buscar();
        }}
      >
        <label className="campo campo--largo">
          <span>Pergunta</span>
          <input
            value={pergunta}
            onChange={(e) => {
              setPergunta(e.target.value);
              setEsperado(null);
            }}
            maxLength={500}
          />
        </label>
        <button type="submit" className="btn btn--primario" disabled={buscando || !pergunta.trim()}>
          {buscando ? 'Buscando...' : 'Buscar'}
        </button>
      </form>
      {esperado && (
        <p className="nota">
          Trecho certo desta pergunta: <strong>{esperado}</strong> (destacado nas colunas).
        </p>
      )}
      {erro && <CaixaErro erro={erro} />}
      {resultado && (
        <div className={`colunas colunas--4 colunas--alinhadas ${buscando ? 'lab-recarregando' : ''}`}>
          {resultado.colunas.map((c) => (
            <section key={c.nome} className="coluna-busca" style={{ gridRow: `span ${linhas}` }}>
              <h3 className="lab-h3">
                {c.titulo} {c.ms !== null && <span className="mudo">· {fmt(c.ms, 0)} ms</span>}
              </h3>
              <p className="nota">{EXPLICA[c.nome]}</p>
              {c.erro ? (
                <CaixaErro erro={new ErroLab(c.erro, c.erro.includes('Aula 0') ? 501 : null)} />
              ) : c.itens.length === 0 ? (
                <p className="nota">Nenhum trecho (no BM25: nenhuma palavra da pergunta aparece na base).</p>
              ) : (
                <ol className="ranking">
                  {c.itens.map((t, i) => {
                    const certo = esperado === `${t.doc} · ${t.secao}`;
                    const abaixo = c.nome === 'hibrido_rerank' && resultado.kb_backend === 'hibrido' && t.score < resultado.limiar;
                    return (
                      <li
                        key={chaveItem(t)}
                        className={`ranking__item ${i >= resultado.top_k ? 'ranking__item--fora' : ''} ${certo ? 'ranking__item--certo' : ''}`}
                      >
                        <div className="ranking__topo">
                          <span className="ranking__pos">{i + 1}</span>
                          <span title={`${t.doc} v${t.versao} · ${t.secao}`}>
                            {t.doc.replace(/\.md$/, '')} · {t.secao}
                            {certo && <strong className="ok"> ✓ certo</strong>}
                            {t.status !== 'vigente' && <strong className="critico"> ! substituído</strong>}
                          </span>
                          <span className="ranking__score num">{fmt(t.score, c.nome === 'hibrido' ? 4 : c.nome === 'v2' ? 3 : 2)}</span>
                        </div>
                        <p className="ranking__texto">
                          <Extra coluna={c.nome} item={t} hibrida={hibrida} />
                          {abaixo && <span className="alerta"> · abaixo do KB_LIMIAR ({fmt(resultado.limiar, 2)})</span>}
                        </p>
                      </li>
                    );
                  })}
                </ol>
              )}
            </section>
          ))}
        </div>
      )}
      {resultado && (
        <p className="nota">
          Os {resultado.top_k} primeiros de cada coluna (KB_TOP_K) são os que iriam para o prompt; os demais aparecem
          apagados. Os scores das colunas não são comparáveis entre si: só a ordem dentro de cada coluna importa.
        </p>
      )}
    </Painel>
  );
}
