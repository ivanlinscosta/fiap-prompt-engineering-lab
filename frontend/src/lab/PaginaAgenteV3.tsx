// Página "Agente v3" (Aula 04): o que o grupo está construindo nos Labs 1 e 2 e as métricas do v2 × v3.
import { useEffect, useRef, useState } from 'react';
import { labV3, useCarga } from './api';
import { GUIAS_V3 } from './guias_v3';
import { GuiaEtapa, Stepper } from './trilha';
import { CaixaErro, fmt } from './ui';
import { PainelBuscaV3 } from './v3/PainelBuscaV3';
import { PainelComparacaoV3 } from './v3/PainelComparacaoV3';
import { PainelGolden } from './v3/PainelGolden';
import { PainelJuiz } from './v3/PainelJuiz';
import { PainelLimiarV3 } from './v3/PainelLimiarV3';
import { PainelRaioXV2 } from './v3/PainelRaioXV2';
import { PainelRegressao } from './v3/PainelRegressao';
import './lab.css';

const BASE = '#/agente-v3';

const GRUPOS = [
  {
    nome: 'Abertura',
    abas: [{ id: 'raio-x', rotulo: 'Raio-X do v2', descricao: 'onde o v2 erra' }],
  },
  {
    nome: 'Lab 1 · Busca híbrida',
    abas: [
      { id: 'busca', rotulo: 'Busca', descricao: 'quatro buscas lado a lado' },
      { id: 'comparacao', rotulo: 'Comparação', descricao: 'Hit@3, MRR e tempo' },
      { id: 'limiar', rotulo: 'Limiar', descricao: 'escala do reranker' },
    ],
  },
  {
    nome: 'Lab 2 · Avaliação',
    abas: [
      { id: 'golden', rotulo: 'Golden', descricao: 'o gabarito do v3' },
      { id: 'juiz', rotulo: 'Juiz', descricao: 'concorda com o grupo?' },
      { id: 'regressao', rotulo: 'Regressão', descricao: 'v2 × v3 e o placar' },
    ],
  },
] as const;

type Aba = (typeof GRUPOS)[number]['abas'][number]['id'];
const ABAS: readonly { id: Aba }[] = GRUPOS.flatMap((g): readonly { id: Aba }[] => g.abas);

function abaDaUrl(): Aba {
  const pedida = window.location.hash.split('/')[2];
  return (ABAS.find((a) => a.id === pedida)?.id ?? 'raio-x') as Aba;
}

function MenuResultados({ aba }: { aba: Aba }) {
  return (
    <nav className="menu" aria-label="Resultados">
      {GRUPOS.map((g) => (
        <div key={g.nome} className="menu__grupo">
          <span className="menu__titulo">{g.nome}</span>
          <ul>
            {g.abas.map((a) => (
              <li key={a.id}>
                <a href={`${BASE}/${a.id}`} className={`menu__item ${aba === a.id ? 'menu__item--ativo' : ''}`} aria-current={aba === a.id ? 'page' : undefined}>
                  <span className="menu__rotulo">{a.rotulo}</span>
                  <span className="menu__descricao">{a.descricao}</span>
                </a>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}

export function PaginaAgenteV3() {
  const [aba, setAba] = useState<Aba>(abaDaUrl);
  // ?etapa=l1p2 na URL abre o guia dessa etapa (dá para mandar o link de uma etapa para a turma).
  const [aberta, setAberta] = useState<string | null>(() => new URLSearchParams(window.location.search).get('etapa'));
  const progresso = useCarga(() => labV3.progresso(), []);
  const resultados = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const ouvir = () => {
      setAba(abaDaUrl());
      resultados.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };
    window.addEventListener('hashchange', ouvir);
    return () => window.removeEventListener('hashchange', ouvir);
  }, []);

  const cfg = progresso.dados?.config;
  const passos = progresso.dados?.passos ?? [];
  const atual = passos.find((p) => p.status !== 'ok') ?? null;
  const passoAberto = passos.find((p) => p.id === aberta) ?? null;
  const guiaAberto = GUIAS_V3.find((g) => g.id === aberta) ?? null;
  const feitas = passos.filter((p) => p.status === 'ok').length;

  return (
    <div className="app app--lab">
      <header className="cabecalho">
        <div className="cabecalho__marca">
          <span className="eyebrow">Aula 04 · Busca híbrida, reranking e avaliação</span>
          <h1 className="lab-titulo">Quantum Knowledge Agent · v3</h1>
        </div>
        <div className="cabecalho__acoes">
          {cfg && (
            <span className="cabecalho__produto">
              KB_BACKEND=<strong>{cfg.kb_backend}</strong> · candidatos {cfg.kb_candidatos} · top-k {cfg.kb_top_k} · limiar{' '}
              {fmt(cfg.kb_limiar, 2)}
              {cfg.kb_backend === 'hibrido' ? ' (escala do reranker)' : ''}
            </span>
          )}
          <a className="btn btn--secundario" href="#/agente-v2">
            ← Agente v2
          </a>
          <a className="btn btn--secundario" href="#/">
            Chat
          </a>
        </div>
      </header>

      <main className="principal">
        <div className="lab-coluna">
          <section className="trilha" aria-label="O que o grupo desenvolve">
            <div className="trilha__cabeca">
              <h2>
                O que o seu grupo desenvolve{' '}
                {passos.length > 0 && (
                  <span className="mudo">
                    · {feitas} de {passos.length} etapas
                  </span>
                )}
              </h2>
              <button type="button" className="btn btn--link" onClick={progresso.recarregar}>
                Verificar de novo
              </button>
            </div>
            {progresso.erro && <CaixaErro erro={progresso.erro} />}
            {cfg && !cfg.reranker_baixado && (
              <p className="trilha__dica">
                <span className="alerta">O modelo do reranker ainda não foi baixado nesta máquina.</span>{' '}
                <span className="mudo">
                  Antes da Parte 3, rode no terminal: <code>python reranker.py "teste"</code> (~470 MB, uma vez).
                </span>
              </p>
            )}
            {passos.length > 0 && (
              <Stepper passos={passos} selecionado={aberta} onSelecionar={(id) => setAberta((a) => (a === id ? null : id))} />
            )}
            {passoAberto && guiaAberto ? (
              <GuiaEtapa passo={passoAberto} guia={guiaAberto} onFechar={() => setAberta(null)} base={BASE} />
            ) : (
              passos.length > 0 && (
                <p className="trilha__dica">
                  {atual ? (
                    <>
                      Próxima etapa: <strong>{atual.titulo}</strong> <span className="mudo">({atual.etapa})</span>.{' '}
                      <button type="button" className="btn btn--link" onClick={() => setAberta(atual.id)}>
                        Ver o que fazer
                      </button>
                      <span className="mudo"> · clique em qualquer etapa para ver o passo a passo</span>
                    </>
                  ) : (
                    <>
                      <strong className="ok">Agente v3 completo.</strong>{' '}
                      <span className="mudo">Clique em uma etapa para rever o que foi feito.</span>
                    </>
                  )}
                </p>
              )
            )}
          </section>

          <div className="resultados" ref={resultados}>
            <MenuResultados aba={aba} />
            <div className="resultados__painel">
              {aba === 'raio-x' && <PainelRaioXV2 />}
              {aba === 'busca' && <PainelBuscaV3 />}
              {aba === 'comparacao' && <PainelComparacaoV3 onComparado={progresso.recarregar} />}
              {aba === 'limiar' && <PainelLimiarV3 />}
              {aba === 'golden' && <PainelGolden atualizarProgresso={progresso.recarregar} />}
              {aba === 'juiz' && <PainelJuiz atualizarProgresso={progresso.recarregar} />}
              {aba === 'regressao' && <PainelRegressao atualizarProgresso={progresso.recarregar} />}
            </div>
          </div>
        </div>
      </main>

      <footer className="rodape">AI AGENTS, KNOWLEDGE MANAGEMENT AND PROMPT ENGINEERING · AULA 04</footer>
    </div>
  );
}
