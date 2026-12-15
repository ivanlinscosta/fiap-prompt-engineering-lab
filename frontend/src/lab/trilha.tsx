// Peças da trilha de etapas, comuns às páginas Agente v2 (Aula 03) e Agente v3 (Aula 04).
import { useState } from 'react';
import type { Passo } from './api';
import type { Guia } from './guias';

export const STATUS: Record<Passo['status'], string> = { ok: 'feito', todo: 'a fazer', pendente: 'falta rodar', erro: 'com erro' };

/** As etapas que o grupo desenvolve. Clicar numa etapa abre o guia dela logo abaixo. */
export function Stepper({
  passos,
  selecionado,
  onSelecionar,
}: {
  passos: Passo[];
  selecionado: string | null;
  onSelecionar: (id: string) => void;
}) {
  const atual = passos.findIndex((p) => p.status !== 'ok');
  return (
    <ol className="stepper__lista">
      {passos.map((p, i) => (
        <li
          key={p.id}
          className={[
            'etapa',
            `etapa--${p.status}`,
            i === atual ? 'etapa--atual' : '',
            selecionado === p.id ? 'etapa--aberta' : '',
            i > 0 && passos[i - 1].status === 'ok' ? 'etapa--ligada' : '',
          ].join(' ')}
        >
          <button
            type="button"
            onClick={() => onSelecionar(p.id)}
            aria-expanded={selecionado === p.id}
            aria-controls="guia-etapa"
            aria-current={i === atual ? 'step' : undefined}
          >
            <span className="etapa__circulo" aria-hidden="true">
              {p.status === 'ok' ? '✓' : p.status === 'erro' ? '!' : i + 1}
            </span>
            <span className="etapa__nome">{p.titulo}</span>
            <span className="sr-only">
              {p.etapa}, {STATUS[p.status]}. Mostrar o que fazer.
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}

export function Codigo({ arquivo, legenda, trecho }: { arquivo: string; legenda: string; trecho: string }) {
  const [copiado, setCopiado] = useState(false);
  const copiar = () => {
    void navigator.clipboard?.writeText(trecho).then(() => {
      setCopiado(true);
      setTimeout(() => setCopiado(false), 1500);
    });
  };
  return (
    <figure className="codigo">
      <figcaption>
        <span>
          <code>{arquivo}</code> <span className="mudo">· {legenda}</span>
        </span>
        <button type="button" className="btn btn--link" onClick={copiar}>
          {copiado ? 'Copiado' : 'Copiar'}
        </button>
      </figcaption>
      <pre>
        <code>{trecho}</code>
      </pre>
    </figure>
  );
}

/** O guia da etapa escolhida: o que fazer, onde, por quê, o código para completar e como testar. */
export function GuiaEtapa({
  passo,
  guia,
  onFechar,
  base = '#/agente-v2',
}: {
  passo: Passo;
  guia: Guia;
  onFechar: () => void;
  base?: string;
}) {
  return (
    <div className="guia" id="guia-etapa" role="region" aria-label={`O que fazer: ${passo.titulo}`}>
      <header className="guia__cabeca">
        <div>
          <span className="guia__etapa">
            {passo.etapa} · {guia.tempo}
          </span>
          <h2>{passo.titulo}</h2>
          <p className="guia__objetivo">{guia.objetivo}</p>
        </div>
        <button type="button" className="btn btn--link" onClick={onFechar}>
          Fechar
        </button>
      </header>

      <p className={`guia__situacao guia__situacao--${passo.status}`}>
        <strong>Agora: {STATUS[passo.status]}.</strong> {passo.detalhe}
      </p>

      <div className="guia__grade">
        <section>
          <h3>Por que</h3>
          <p>{guia.porque}</p>
          <h3>Onde mexer</h3>
          <ul className="guia__arquivos">
            {guia.arquivos.map((a) => (
              <li key={a.arquivo + a.oque}>
                <code>{a.arquivo}</code> <span className="mudo">· {a.oque}</span>
              </li>
            ))}
          </ul>
          <h3>Passo a passo</h3>
          <ol className="guia__passos">
            {guia.passos.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ol>
        </section>
        <section>
          <h3>Código para completar</h3>
          {guia.codigo.map((c) => (
            <Codigo key={c.arquivo + c.legenda} {...c} />
          ))}
          <h3>Como testar</h3>
          <Codigo arquivo="terminal (backend/)" legenda="rode" trecho={guia.teste.comando} />
          <p className="guia__espera">{guia.teste.espera}</p>
          <a className="btn btn--secundario" href={`${base}/${guia.painel.aba}`}>
            Ver o resultado em {guia.painel.rotulo} ↓
          </a>
        </section>
      </div>
    </div>
  );
}
