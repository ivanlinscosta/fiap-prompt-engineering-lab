import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { PaginaAgenteV2 } from './lab/PaginaAgenteV2';
import { PaginaAgenteV3 } from './lab/PaginaAgenteV3';
import './styles/tokens.css';
import './styles/app.css';

// #/agente-v2 abre a página da Aula 03, #/agente-v3 a da Aula 04; qualquer outro endereço abre o chat.
type Pagina = 'chat' | 'v2' | 'v3';

function paginaDaUrl(): Pagina {
  const h = window.location.hash;
  return h.startsWith('#/agente-v3') ? 'v3' : h.startsWith('#/agente-v2') ? 'v2' : 'chat';
}

function Raiz() {
  const [pagina, setPagina] = useState<Pagina>(paginaDaUrl);
  useEffect(() => {
    const ouvir = () => setPagina(paginaDaUrl());
    window.addEventListener('hashchange', ouvir);
    return () => window.removeEventListener('hashchange', ouvir);
  }, []);
  return pagina === 'v3' ? <PaginaAgenteV3 /> : pagina === 'v2' ? <PaginaAgenteV2 /> : <App />;
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Raiz />
  </StrictMode>,
);
