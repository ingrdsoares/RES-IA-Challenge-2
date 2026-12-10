import { FileText, Layers3 } from 'lucide-react';
import { Brand } from './Header';
import { Mascote } from './Mascote';

export function AccessCover() {
  return (
    <section className="access-cover">
      <Brand />
      <div className="cover-copy">
        <div className="cover-rule" />
        <h2>
          Gestão fiscal para
          <br />
          pequenos negócios.
        </h2>
        <p>
          Consulte normas, acompanhe suas obrigações e tire dúvidas com o
          assistente fiscal.
        </p>
      </div>
      {/* Cena do protótipo: a capivara em pé no "chão" da capa, com sombra e pastas ao lado. */}
      <div className="cover-cena" aria-hidden="true">
        <div className="cover-chao" />
        <div className="cover-pastas">
          <span />
          <span />
          <span />
        </div>
        <div className="cover-capi">
          <span className="cover-sombra" />
          <Mascote
        pose="pasta"
        size={280}
        className="cover-mascote"
        fallback={
          <div className="folder-art" aria-hidden="true">
            <div className="sheet back-sheet" />
            <div className="sheet mid-sheet" />
            <div className="sheet front-sheet">
              <FileText size={28} />
              <div className="ink-bar" />
              <div className="ink-bar short" />
              <div className="ledger" />
              <div className="seal">
                <Layers3 size={28} />
              </div>
            </div>
            <div className="folder-face" />
          </div>
        }
          />
        </div>
      </div>
    </section>
  );
}
