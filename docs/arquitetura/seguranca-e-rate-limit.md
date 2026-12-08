# Arquitetura de Segurança de API & Rate Limiting — Sócio Digital

> **Responsável:** Ingrid Soares (Frente de DevOps & MLOps)  
> **Referência:** Issue E4.5 (Etapa 4: Produção)  
> **Status:** Implementado e Operacional  

---

## 1. Visão Geral da Blindagem da API

O **Sócio Digital** atua sobre dados contábeis e fiscais sensíveis de empresas (MEIs, MEs e EPPs), além de integrar um motor de Recuperação Aumentada por Geração (RAG). A estratégia de segurança foi desenhada sob o princípio de **defesa em profundidade (Defense-in-Depth)**, atuando em três camadas concêntricas:

1. **Borda / Proxy Reverso (Nginx):** Sanitização HTTP, filtragem de métodos e cabeçalhos de proteção estáticos.
2. **Camada de Aplicação (FastAPI Middleware & Dependencies):** Rate limiting elástico baseado em Redis, cabeçalhos de segurança dinâmicos e validação estrita de CSRF.
3. **Isolamento de Dados & Rotação de Segredos:** Segregação multitenant por conta/empresa e gestão centralizada de segredos via variáveis de ambiente.

---

## 2. Limitação de Taxa de Requisições (Rate Limiting via Redis)

Para proteger a API contra ataques de negação de serviço (DDoS), força bruta e consumo abusivo dos modelos de IA, foi implementado o módulo [`backend/api/app/rate_limit.py`](../../backend/api/app/rate_limit.py), operando sobre o **Redis 7**:

### Funcionamento do Algoritmo
* Utiliza um script atômico em Lua executado no Redis para incremento e expiração com janela deslizante fixa (*Token Counter com TTL*).
* A chave de identificação do cliente é a **conta da sessão validada** (`acc_<id da conta>`): o cookie `sd_session` só conta depois de conferido no banco (sessão existente e não expirada), e o token nunca vai para o Redis nem para os logs. Sem sessão válida, inclusive com um cookie inventado, usa o **endereço IP** confiável do cliente (`ip_<addr>`), para que o cliente anônimo não escolha o próprio contador.
* O IP vem de `request.client`, e não do cabeçalho `X-Forwarded-For` cru (que o cliente forja). O uvicorn só aceita o `X-Forwarded-For` de proxies da rede interna (`--forwarded-allow-ips` no [`Dockerfile`](../../backend/api/Dockerfile)), e o nginx o reescreve com o IP real (ver a seção 2.1).
* O limite geral é uma dependência global do `create_app`: vale para **todas as rotas**. As rotas de IA somam o próprio limite (`ai_rag`).
* Em caso de indisponibilidade transitória do Redis, os limites por minuto adotam comportamento *fail-open* com log de aviso, impedindo que falhas de cache derrubem a API. A cota diária de IA faz o contrário (*fail-closed*): sem Redis, as perguntas ao assistente recebem HTTP 503, porque o teto de gasto com o LLM não pode depender da disponibilidade do Redis.

### Políticas de Limitação por Categoria

| Categoria / Namespace | Limite Padrão | Janela | Headers Retornados | Comportamento ao Exceder |
| :--- | :--- | :--- | :--- | :--- |
| **Geral da API (`general`)** | 120 req / min | 60 seg | `X-RateLimit-Limit`, `Remaining`, `Reset` | HTTP 429 com `Retry-After` |
| **Consultas RAG / Chat (`ai_rag`)** | 20 req / min | 60 seg | `X-RateLimit-Limit`, `Remaining`, `Reset` | HTTP 429 com `Retry-After` |
| **Cota diária de IA, por conta** (`RATE_LIMIT_AI_PER_DAY`) | 100 perguntas | até a meia-noite de Brasília | `Retry-After` | HTTP 429; um novo login não renova a cota |
| **Cota diária de IA, global** (`RATE_LIMIT_AI_GLOBAL_PER_DAY`) | 2.000 perguntas (~US$ 6 na DeepSeek) | até a meia-noite de Brasília | `Retry-After` | HTTP 429 para todos; barra quem cria muitas contas para multiplicar a cota |
| **Cadastro, login e redefinição de senha** | 5 falhas por conta e 20 por IP | 15 min | `Retry-After: 900` | HTTP 429; sem Redis, 503 (*fail-closed*) |

### Resposta de Bloqueio HTTP 429
```json
{
  "error": {
    "code": "rate_limited",
    "message": "Limite de requisições excedido. Tente novamente em 42 segundos.",
    "fields": []
  }
}
```

A mensagem é sempre texto, que o frontend exibe como está. Na cota diária, ela diz se o limite estourado foi o da conta ou o global. Em `POST /conversas/{id}/mensagens`, a cota só é debitada depois da `Idempotency-Key`: o retry da mesma operação devolve a operação já criada (HTTP 202), mesmo com a cota esgotada, e não gasta outra pergunta.

### 2.1 Proxy: IP real, ritmo por IP e conexões lentas

O caminho até a API é `cliente → Cloudflare → cloudflared → nginx → API`. Na VM da Azure o túnel é nomeado, com domínio próprio; nos deploys de teste (PC e Linux) é o túnel gratuito. Cada camada só confia no `X-Forwarded-For` vindo da rede interna (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 127.0.0.1), então um valor forjado pelo cliente é ignorado.

| Camada | Proteção |
| :--- | :--- |
| **nginx** ([`frontend/nginx.conf`](../../frontend/nginx.conf)) | `real_ip` recupera o IP do cliente; `/api/` limitado a 20 req/s por IP com rajada de 60; até 30 conexões simultâneas por IP; cabeçalho em até 10 s e corpo sem pausa maior que 30 s (*slowloris*). Excesso: HTTP 429. |
| **Cloudflare** (borda, [`docs/deploy-azure.md`](../deploy-azure.md#4-domínio-e-túnel-da-cloudflare)) | HTTPS, mitigação de DDoS sem limite de volume, WAF gerenciado e regra de rate limit em `/api/` (250 req/10 s por IP). A VM não abre portas para a web: o túnel é de saída, então o IP dela não serve para contornar a borda. |
| **uvicorn** | `--limit-concurrency 100`: acima disso responde 503 em vez de esgotar a memória. |

O nginx e o uvicorn seguram abuso de uma origem só. Um ataque volumétrico distribuído (DDoS) é absorvido antes, na Cloudflare.

---

## 3. Cabeçalhos HTTP de Segurança (Security Headers)

Injetados automaticamente pelo middleware [`security_headers_middleware`](../../backend/api/app/main.py) e reforçados no proxy Nginx:

* **Strict-Transport-Security (HSTS):** `max-age=31536000; includeSubDomains; preload` (força HTTPS estrito em navegadores modernos).
* **X-Content-Type-Options:** `nosniff` (impede ataques de MIME sniffing).
* **X-Frame-Options:** `DENY` (proteção absoluta contra *clickjacking* e embutimento em iframes maliciosos).
* **Referrer-Policy:** `strict-origin-when-cross-origin` (protege vazamento de caminhos de URLs internas em requisições externas).
* **Permissions-Policy:** `geolocation=(), microphone=(), camera=(), payment=()` (desabilita APIs invasivas do navegador não utilizadas pela plataforma).
* **Content-Security-Policy (CSP):** `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; connect-src 'self' http: https:; frame-ancestors 'none';`

---

## 4. Rotação de Segredos e Gestão de Variáveis de Ambiente

As credenciais e segredos da aplicação são parametrizados na classe [`Settings`](../../backend/api/app/config.py) e injetados via variáveis de ambiente no [`backend/compose.prod.yaml`](../../backend/compose.prod.yaml):

* `APP_SECRET_KEY`: Chave de entropia criptográfica (mínimo 16 caracteres) para derivação de tokens e hash de cookies.
* `POSTGRES_PASSWORD` e `S3_SECRET_KEY`: Segredos com obrigatoriedade estrita (`:?Variavel obrigatoria`), impedindo a inicialização do contêiner com senhas padrão em produção.
* `COOKIE_SECURE`: Ativado por padrão (`true`) em ambientes não locais, garantindo a flag `Secure` em todos os cookies de sessão (`sd_session`) e CSRF (`sd_csrf`).
