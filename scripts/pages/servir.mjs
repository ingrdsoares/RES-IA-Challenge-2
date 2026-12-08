// Serve docs/ em /RES-IA-Challenge-2/, como o GitHub Pages.
// Uso: node scripts/pages/servir.mjs [porta]
import { createServer } from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

export const PREFIXO = '/RES-IA-Challenge-2/';
const RAIZ = fileURLToPath(new URL('../../docs/', import.meta.url));
const TIPOS = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.webp': 'image/webp',
  '.woff2': 'font/woff2',
  '.pdf': 'application/pdf',
  '.md': 'text/markdown; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
};

async function responder(req, res) {
  const caminho = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (!caminho.startsWith(PREFIXO)) {
    res.writeHead(404).end('fora do prefixo');
    return;
  }
  const relativo = normalize(caminho.slice(PREFIXO.length));
  const arquivo = join(RAIZ, relativo);
  if (!arquivo.startsWith(RAIZ.replace(/[\\/]$/, '') + sep) && arquivo !== RAIZ.replace(/[\\/]$/, '')) {
    res.writeHead(403).end();
    return;
  }
  try {
    let alvo = arquivo;
    const info = await stat(alvo);
    if (info.isDirectory()) {
      if (!caminho.endsWith('/')) {
        res.writeHead(301, { Location: caminho + '/' }).end();
        return;
      }
      alvo = join(alvo, 'index.html');
    }
    const corpo = await readFile(alvo);
    res.writeHead(200, { 'Content-Type': TIPOS[extname(alvo)] ?? 'application/octet-stream' });
    res.end(corpo);
  } catch {
    res.writeHead(404).end('não encontrado');
  }
}

export function servir({ porta = 0 } = {}) {
  return new Promise((resolve) => {
    const servidor = createServer(responder);
    servidor.listen(porta, '127.0.0.1', () => {
      const { port } = servidor.address();
      resolve({
        url: `http://127.0.0.1:${port}${PREFIXO}`,
        fechar: () => new Promise((ok) => servidor.close(() => ok())),
      });
    });
  });
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const { url } = await servir({ porta: Number(process.argv[2] ?? 4173) });
  console.log(url);
}
