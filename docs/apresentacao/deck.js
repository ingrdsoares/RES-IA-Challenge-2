/* Motor da apresentação: navegação pelo teclado, endereço #n por slide e escala 16:9.
   Funções puras exportadas para teste (tests/pages/deck.test.mjs). */
(function (raiz, fabrica) {
  var api = fabrica();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else {
    raiz.Deck = api;
    if (typeof document !== 'undefined') {
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', api.iniciar);
      else api.iniciar();
    }
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var BASE = { w: 1600, h: 900 };
  var NOMES_BLOCO = {
    abertura: 'Abertura',
    solucao: 'Solução',
    'como-funciona': 'Como funciona',
    resultados: 'Resultados',
    engenharia: 'Engenharia',
    fechamento: 'Fechamento',
    apendice: 'Apêndice',
  };

  function indiceDoHash(hash, total) {
    var m = /^#(\d+)$/.exec(hash || '');
    if (!m) return 0;
    var n = parseInt(m[1], 10);
    if (n < 1) return 0;
    return Math.min(n, total) - 1;
  }

  function hashDoIndice(i) {
    return '#' + (i + 1);
  }

  function proximo(i, total) {
    return Math.min(i + 1, total - 1);
  }

  function anterior(i) {
    return Math.max(i - 1, 0);
  }

  function escalaPara(largura, altura, base) {
    base = base || BASE;
    return Math.min(largura / base.w, altura / base.h);
  }

  /* ---------- navegador ---------- */

  function iniciar() {
    var slides = Array.prototype.slice.call(document.querySelectorAll('.slide'));
    if (!slides.length) return;
    var roteiro = slides.filter(function (s) { return s.dataset.bloco !== 'apendice'; });
    // Apêndice sempre depois do roteiro, mesmo se estiver fora de ordem no HTML.
    slides = roteiro.concat(slides.filter(function (s) { return s.dataset.bloco === 'apendice'; }));
    var total = slides.length;
    var atual = -1;
    var pilha = [];
    var raizDoc = document.documentElement;

    var rodapeBloco = document.querySelector('[data-rodape-bloco]');
    var rodapeNumero = document.querySelector('[data-rodape-numero]');
    var painel = document.querySelector('[data-atalhos]');

    renderMetricas();

    function ajustarEscala() {
      raizDoc.style.setProperty('--escala', escalaPara(window.innerWidth, window.innerHeight));
    }

    function mostrar(i, { gravar = true } = {}) {
      if (i === atual) return;
      slides.forEach(function (s, k) {
        var ativo = k === i;
        s.classList.toggle('ativo', ativo);
        s.setAttribute('aria-hidden', ativo ? 'false' : 'true');
        if ('inert' in s) s.inert = !ativo;
      });
      atual = i;
      var s = slides[i];
      var bloco = s.dataset.bloco;
      if (rodapeBloco) {
        rodapeBloco.textContent = NOMES_BLOCO[bloco] || '';
        rodapeBloco.dataset.bloco = bloco || '';
      }
      if (rodapeNumero) {
        rodapeNumero.textContent = bloco === 'apendice' ? 'Apêndice' : i + 1 + ' / ' + roteiro.length;
      }
      var titulo = s.querySelector('h1, h2');
      document.title = (titulo ? titulo.textContent.trim() + ' · ' : '') + 'Sócio Digital · Apresentação';
      if (gravar && location.hash !== hashDoIndice(i)) history.replaceState(null, '', hashDoIndice(i));
    }

    function irPara(i) {
      mostrar(Math.max(0, Math.min(i, total - 1)));
    }

    function saltar(atalho) {
      var alvo = slides.findIndex(function (s) { return s.dataset.atalho === atalho; });
      if (alvo < 0 || alvo === atual) return;
      pilha.push(atual);
      irPara(alvo);
    }

    function voltar() {
      if (pilha.length) irPara(pilha.pop());
    }

    function alternarAtalhos(forcar) {
      if (!painel) return;
      var abrir = typeof forcar === 'boolean' ? forcar : painel.hidden;
      painel.hidden = !abrir;
    }

    function telaCheia() {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (raizDoc.requestFullscreen) raizDoc.requestFullscreen().catch(function () {});
    }

    document.addEventListener('keydown', function (e) {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      var t = e.target;
      if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
      var tecla = e.key;
      var feito = true;
      switch (tecla) {
        case 'ArrowRight':
        case 'PageDown':
        case ' ':
          irPara(proximo(atual, total));
          break;
        case 'ArrowLeft':
        case 'PageUp':
          irPara(anterior(atual));
          break;
        case 'Home':
          irPara(0);
          break;
        case 'End':
          irPara(roteiro.length - 1);
          break;
        case 'Backspace':
          voltar();
          break;
        case 'Escape':
          alternarAtalhos(false);
          break;
        case '?':
          alternarAtalhos();
          break;
        default:
          var k = tecla.toLowerCase();
          if (k === 'f') telaCheia();
          else if (k === 'm' || k === 'a' || k === 'g') saltar(k);
          else feito = false;
      }
      if (feito) e.preventDefault();
    });

    document.addEventListener('click', function (e) {
      var alvo = e.target.closest ? e.target.closest('[data-acao]') : null;
      if (!alvo) return;
      var acao = alvo.dataset.acao;
      if (acao === 'voltar') voltar();
      else if (acao === 'proximo') irPara(proximo(atual, total));
      else if (acao === 'anterior') irPara(anterior(atual));
      else if (acao === 'atalhos') alternarAtalhos();
      else if (acao === 'tela-cheia') telaCheia();
      else return;
      e.preventDefault();
    });

    window.addEventListener('hashchange', function () {
      mostrar(indiceDoHash(location.hash, total), { gravar: false });
    });
    window.addEventListener('resize', ajustarEscala);

    ajustarEscala();
    mostrar(indiceDoHash(location.hash, total));
    raizDoc.classList.add('deck-pronto');
  }

  function renderMetricas() {
    var mc = typeof window !== 'undefined' ? window.MetricasCards : null;
    if (!mc) return;
    document.querySelectorAll('[data-metricas]').forEach(function (c) {
      var ids = c.dataset.metricas ? c.dataset.metricas.split(',') : undefined;
      mc.renderCartoes(c, window.METRICAS, { ids: ids });
    });
    document.querySelectorAll('[data-metricas-tabela]').forEach(function (c) {
      mc.renderTabela(c, window.METRICAS);
    });
    var provisorio = !window.METRICAS || window.METRICAS.provisorio;
    document.querySelectorAll('[data-pdf]').forEach(function (a) {
      a.hidden = provisorio;
    });
  }

  return {
    indiceDoHash: indiceDoHash,
    hashDoIndice: hashDoIndice,
    proximo: proximo,
    anterior: anterior,
    escalaPara: escalaPara,
    iniciar: iniciar,
  };
});
