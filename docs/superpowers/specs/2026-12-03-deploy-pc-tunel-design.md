# Deploy de teste no PC com Cloudflare Tunnel — design

**Data:** 03/12/2026 · **Tamanho:** mudança pequena (configuração, um script e um guia)

## Intenção

Colocar o Sócio Digital no ar a partir do PC do Lucas para os colegas do Grupo 08 testarem
pela internet. É um teste: o endereço pode mudar e o PC pode estar desligado. Depois, a
aplicação vai para a Azure, então o que rodar no PC deve ser o mesmo artefato que irá para lá.

## Objetivos

- Os colegas abrem um link HTTPS, criam conta e usam o Assistente, a Situação fiscal e a Biblioteca.
- O que roda no PC são as imagens publicadas pelo CD no GHCR, com `backend/compose.prod.yaml`,
  as mesmas que irão para a Azure.
- Subir e atualizar o ambiente com um comando.

## Fora do escopo

- Domínio próprio, Cloudflare Access e lista de e-mails autorizados.
- Ficar no ar sozinho depois de reiniciar o PC (serviço do Windows).
- Popular o catálogo jurídico com mais normas e carregar a base completa: é outro projeto.
- Mudanças no código da aplicação.

## Anti-objetivos

- Expor Postgres, Redis, Qdrant, S3 ou a API direto: só o frontend (nginx :3000) passa pelo túnel.
- Abrir porta no roteador.
- Versionar segredos.

## Restrições encontradas no código

- `security.py`: o CSRF exige que o `Origin` esteja em `ALLOWED_ORIGINS`. O endereço gratuito
  (`*.trycloudflare.com`) muda a cada início do túnel, então a origem precisa ser atualizada e
  a API, o worker e o dispatcher recriados a cada subida.
- `COOKIE_SECURE=true` (padrão de produção) funciona porque o túnel entrega HTTPS.
- O nginx do frontend já encaminha `/api/` para a API: basta o túnel apontar para `localhost:3000`.
- O compose de produção usa o projeto `socio-digital-prod`, com volumes próprios, mas as mesmas
  portas do de desenvolvimento: os dois não rodam ao mesmo tempo.
- Sem SMTP, só a recuperação de senha responde 503, o que é aceitável no teste.
- O snapshot do Qdrant no DVC é parcial (6.975 de 153.001 trechos da `knowledge_base_v2`; uma
  norma em `legal_versions_v1`). O Assistente consulta o catálogo jurídico, então, sem novas
  normas, perguntas fora do art. 13 da LC 123 recebem recusa.

## Abordagens consideradas

| Abordagem | Troca | Decisão |
|---|---|---|
| Cloudflare Tunnel com endereço gratuito | Sem custo nem porta aberta; endereço muda a cada subida e sem controle de acesso | **Escolhida** (teste) |
| Cloudflare Tunnel + domínio + Access | Endereço fixo e lista de e-mails; ~US$ 10/ano | Para depois, se o teste virar uso contínuo |
| Tailscale | Rede privada, mais seguro; cada colega instala o app | Descartada: atrito para o grupo e não ajuda na Azure |
| Porta aberta no roteador | Expõe o IP de casa, CGNAT, HTTPS por conta própria | Descartada |

## Design

1. **`scripts/deploy-pc.ps1`** (PowerShell, o PC é Windows):
   - confere Docker, `cloudflared` e `backend/.env.prod` (cópia preenchida do
     `.env.prod.example`, fora do Git);
   - para a stack de desenvolvimento se ela estiver de pé (portas iguais);
   - inicia `cloudflared tunnel --url http://localhost:3000` em segundo plano, lê o endereço
     `https://<aleatório>.trycloudflare.com` do log e grava em `backend/.env.prod` como
     `FRONTEND_URL` e `ALLOWED_ORIGINS`;
   - `docker compose -f backend/compose.prod.yaml --env-file backend/.env.prod pull` e `up -d --wait`;
   - confere `/ready` pelo endereço público e imprime o link para mandar aos colegas;
   - com `-Parar`, derruba o túnel e a stack.
2. **Dados no primeiro uso:** restaurar o snapshot do DVC no Qdrant de produção
   (`dvc pull` + `scripts/qdrant_snapshot.py restaurar` apontando para a porta do Qdrant de
   produção) e ingerir o excerto da LC 123 no catálogo, como no guia DeepSeek. A carga da base
   completa fica para o projeto de dados.
3. **Atualização:** rodar o script de novo; ele baixa a imagem de `IMAGE_TAG` e recria só o que mudou.
4. **Guia `docs/deploy-pc.md`:** pré-requisitos, preenchimento do `.env.prod`, primeiro uso, o
   que mandar aos colegas, como parar, riscos e o caminho para a Azure (o mesmo compose numa VM,
   ou túnel com domínio).

## Riscos aceitos

- Quem tiver o link pode se cadastrar e gastar crédito da DeepSeek. Mitigação: o link só circula
  no grupo, muda a cada subida, o rate limit de IA é de 20/min por sessão, e o crédito da
  DeepSeek é pré-pago (carregar pouco).
- Os dados dos colegas ficam no PC e as perguntas vão para a DeepSeek: o guia pede para usar
  só empresas e documentos fictícios.

## Deixado para quem implementar

- Como esperar o endereço aparecer no log do `cloudflared` (tempo limite e mensagem de erro).
- Valor de `IMAGE_TAG` (`latest` da `main`, ou o SHA do último merge).
- Se `qdrant_snapshot.py` aceita a URL do Qdrant por argumento ou variável; se não, ajuste mínimo no script.
