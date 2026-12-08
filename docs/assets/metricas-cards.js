/* Cartões de métrica da landing e da apresentação. Lê window.METRICAS (metricas.js). */
(function (raiz, fabrica) {
  var api = fabrica();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else raiz.MetricasCards = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var ROTULOS = { ok: 'Meta atingida', abaixo: 'Abaixo da meta', nd: 'N/D · sem medição' };

  function statusMetrica(m) {
    if (m.valor === null || m.valor === undefined) return 'nd';
    var atingiu = m.sentido === 'menor' ? m.valor <= m.meta : m.valor >= m.meta;
    return atingiu ? 'ok' : 'abaixo';
  }

  function casas(numero) {
    var texto = String(numero);
    var ponto = texto.indexOf('.');
    return ponto < 0 ? 0 : Math.min(3, texto.length - ponto - 1);
  }

  function numero(n, maxCasas) {
    return new Intl.NumberFormat('pt-BR', { maximumFractionDigits: maxCasas }).format(n);
  }

  function formatar(n, formato) {
    if (n === null || n === undefined) return 'N/D';
    if (formato === 'percentual') {
      var pct = Math.round(n * 100000) / 1000;
      return numero(pct, Math.max(0, casas(n) - 2)) + '%';
    }
    if (formato === 'segundos') return numero(n, casas(n)) + ' s';
    return numero(n, casas(n));
  }

  function formatarValor(m) {
    return formatar(m.valor, m.formato);
  }

  function formatarMeta(m) {
    return 'meta ' + (m.sentido === 'menor' ? '≤ ' : '≥ ') + formatar(m.meta, m.formato);
  }

  function fracao(n, escala) {
    var f = n / escala;
    return Math.round(Math.min(1, Math.max(0, f)) * 10000) / 10000;
  }

  function posicaoBarra(m) {
    var escala = m.escala || 1;
    return { valor: fracao(m.valor, escala), meta: fracao(m.meta, escala) };
  }

  function el(tag, classe, texto) {
    var e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto !== undefined) e.textContent = texto;
    return e;
  }

  function faixaProvisoria(dados) {
    return el('p', 'faixa-provisoria',
      'Valores provisórios: a atualizar · medição de ' + dataBR(dados.atualizado_em));
  }

  function dataBR(iso) {
    var p = String(iso || '').split('-');
    return p.length === 3 ? p[2] + '/' + p[1] + '/' + p[0] : String(iso || '');
  }

  function cartao(m) {
    var status = statusMetrica(m);
    var c = el('article', 'cartao metrica metrica--' + status);
    c.dataset.id = m.id;
    c.appendChild(el('span', 'selo selo--' + status, ROTULOS[status]));
    c.appendChild(el('strong', 'metrica__valor', formatarValor(m)));
    c.appendChild(el('span', 'metrica__nome', m.nome));
    if (status !== 'nd') {
      var pos = posicaoBarra(m);
      var trilho = el('div', 'metrica__trilho');
      trilho.setAttribute('aria-hidden', 'true');
      var preench = el('span', 'metrica__preenchimento');
      preench.style.width = pos.valor * 100 + '%';
      var marca = el('span', 'metrica__meta');
      marca.style.left = pos.meta * 100 + '%';
      trilho.appendChild(preench);
      trilho.appendChild(marca);
      c.appendChild(trilho);
    }
    c.appendChild(el('span', 'metrica__alvo', formatarMeta(m)));
    return c;
  }

  function selecionar(dados, ids) {
    if (!ids) return dados.metricas;
    return ids
      .map(function (id) {
        return dados.metricas.find(function (m) { return m.id === id; });
      })
      .filter(Boolean);
  }

  function renderCartoes(container, dados, opcoes) {
    dados = dados || window.METRICAS;
    opcoes = opcoes || {};
    container.textContent = '';
    if (!dados) return;
    if (dados.provisorio) container.appendChild(faixaProvisoria(dados));
    var grade = el('div', 'metricas');
    selecionar(dados, opcoes.ids).forEach(function (m) {
      grade.appendChild(cartao(m));
    });
    container.appendChild(grade);
  }

  function renderTabela(container, dados) {
    dados = dados || window.METRICAS;
    container.textContent = '';
    if (!dados) return;
    if (dados.provisorio) container.appendChild(faixaProvisoria(dados));
    var tabela = el('table', 'tabela-metricas');
    var cab = el('thead');
    var linhaCab = el('tr');
    ['Métrica', 'Valor', 'Meta', 'Status'].forEach(function (t) {
      linhaCab.appendChild(el('th', null, t));
    });
    cab.appendChild(linhaCab);
    tabela.appendChild(cab);
    var corpo = el('tbody');
    dados.metricas.forEach(function (m) {
      var status = statusMetrica(m);
      var tr = el('tr');
      tr.appendChild(el('td', null, m.nome));
      tr.appendChild(el('td', 'num', formatarValor(m)));
      tr.appendChild(el('td', 'num', formatarMeta(m).replace('meta ', '')));
      var td = el('td');
      td.appendChild(el('span', 'selo selo--' + status, ROTULOS[status]));
      tr.appendChild(td);
      corpo.appendChild(tr);
    });
    tabela.appendChild(corpo);
    container.appendChild(tabela);
    container.appendChild(el('p', 'tabela-metricas__fonte',
      'Conjunto: ' + dados.conjunto + ' · medição de ' + dataBR(dados.atualizado_em)));
  }

  return {
    statusMetrica: statusMetrica,
    formatarValor: formatarValor,
    formatarMeta: formatarMeta,
    posicaoBarra: posicaoBarra,
    renderCartoes: renderCartoes,
    renderTabela: renderTabela,
  };
});
