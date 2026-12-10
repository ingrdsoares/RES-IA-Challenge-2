from ipaddress import ip_address
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Erros de validação não ecoam a entrada: ela carrega chaves e senhas.
    model_config = SettingsConfigDict(env_file=None, extra="ignore", hide_input_in_errors=True)

    s3_endpoint: str = "http://localhost:9000"
    s3_public_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "sd_local_user"
    s3_secret_key: str = "sd_local_password"

    database_url: str = "postgresql+psycopg://postgres:sd_local@localhost:5432/socio_digital"
    redis_url: str = "redis://localhost:6379/0"
    cookie_secure: bool = True
    allowed_origins: list[str] = [
        "http://localhost:8000",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
    ]

    agent_timeout: float = Field(default=120, gt=0, le=300)
    agent_round_seconds: int = Field(default=600, ge=30, le=600)
    agent_max_calls: int = Field(default=30, ge=5, le=30)
    agent_token_budget: int = Field(default=1228800, ge=8192, le=2000000)
    agent_max_confirmations: int = Field(default=2, ge=0, le=2)
    agent_step_attempts: int = Field(default=2, ge=1, le=2)

    # Entrega de links de recuperação. Configurar a URL pública no servidor.
    frontend_url: HttpUrl | None = None
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_starttls: bool = True
    smtp_from: str = ""
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")

    @model_validator(mode="after")
    def validate_reset_delivery(self):
        local_mailpit = self.smtp_host in {"mailpit", "localhost", "127.0.0.1", "::1"}
        if not self.smtp_starttls and (
            not local_mailpit or self.smtp_username or self.smtp_password.get_secret_value()
        ):
            raise ValueError("Use STARTTLS para SMTP externo ou autenticado.")
        url = self.frontend_url
        if local_mailpit and not self.smtp_starttls and url is None:
            self.frontend_url = url = HttpUrl("http://localhost:3000")
        if url and (url.fragment or url.query or url.username or url.password):
            raise ValueError("FRONTEND_URL deve apontar para a página pública do aplicativo.")
        if url and url.scheme != "https" and url.host not in {"localhost", "127.0.0.1", "[::1]"}:
            raise ValueError("FRONTEND_URL deve usar HTTPS fora de localhost.")
        if self.smtp_host and self.smtp_starttls:
            host = (url.host or "").strip("[]").rstrip(".").lower() if url else ""
            try:
                public = ip_address(host).is_global
            except ValueError:
                public = "." in host and not host.endswith((".localhost", ".local"))
            if not url or url.scheme != "https" or not public:
                raise ValueError("Defina FRONTEND_URL explicitamente com a URL HTTPS pública.")
        return self

    # Seguranca e Rotacao de Segredos
    app_secret_key: str = Field(
        default="sd_default_secret_dev_key_change_in_prod_1234567890", min_length=16
    )
    hsts_enabled: bool = Field(default=True)

    # Métricas Prometheus na porta interna (sem publicar no host). Desligado, não abre porta.
    metrics_enabled: bool = True
    metrics_port: int = Field(default=9100, ge=1, le=65535)
    dispatcher_metrics_port: int = Field(default=9101, ge=1, le=65535)

    # Rate Limiting
    rate_limit_enabled: bool = Field(default=True)
    rate_limit_requests_per_minute: int = Field(default=120, ge=1)
    rate_limit_ai_per_minute: int = Field(default=20, ge=1)
    # Perguntas ao assistente por dia (horário de Brasília): por conta e somando todas as contas.
    rate_limit_ai_per_day: int = Field(default=100, ge=1)
    rate_limit_ai_global_per_day: int = Field(default=2000, ge=1)

    qdrant_url: HttpUrl = "http://localhost:6333"
    ollama_url: HttpUrl = "http://localhost:11434"
    embedding_model: str = Field(default="qwen3-embedding:0.6b", min_length=1)
    generation_model: str = Field(default="qwen3:8b", min_length=1)
    # Geração: ollama (local) ou API na nuvem. Embeddings e reranker seguem locais.
    llm_provider: Literal["ollama", "google", "deepseek"] = "ollama"
    google_api_key: SecretStr = SecretStr("")
    deepseek_api_key: SecretStr = SecretStr("")
    guide_vision_enabled: bool = False
    google_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    deepseek_base_url: str = "https://api.deepseek.com"
    # Enviado ao Gemini quando o raciocínio não foi pedido; vazio não envia. Os níveis aceitos
    # variam por modelo (ex.: gemini-3.5-flash aceita "minimal"; gemini-3.8-flash não).
    google_reasoning_effort: str = ""
    collection_name: str = Field(default="knowledge_base", min_length=1, max_length=255)
    embedding_dimensions: int = Field(default=1024, ge=32, le=4096)
    top_k: int = Field(default=8, ge=1, le=10)
    candidate_k: int = Field(default=30, ge=1, le=200)
    # Reforço multiplicativo do RRF para natureza "legislacao"; 0 desliga.
    legislation_boost: float = Field(default=0.2, ge=0, le=2, allow_inf_nan=False)
    # Somado ao score do reranker para trechos de legislação; 0 desliga.
    rerank_legislation_boost: float = Field(default=0.0, ge=0, le=1, allow_inf_nan=False)
    # Somado ao score do reranker para tudo o que a busca planejada traz (BUSCA_PLANEJADA);
    # 0,2 calibrado em data/benchmark/recuperacao_dev_ampliado_reforco.md.
    rerank_plano_boost: float = Field(default=0.2, ge=0, le=1, allow_inf_nan=False)
    # Trechos por norma do plano, sem limiar; cada consulta do plano divide essa cota entre as normas.
    plano_trechos_por_norma: int = Field(default=6, ge=1, le=20)
    # Caracteres de trechos vizinhos do mesmo documento somados a cada fonte; 0 desliga.
    context_window_chars: int = Field(default=0, ge=0, le=8000)
    # Máximo de trechos do mesmo documento no top-k (variedade de fontes); 0 desliga.
    max_trechos_por_documento: int = Field(default=0, ge=0, le=10)
    # Pergunta em 1ª pessoa passa por uma chamada curta ao modelo que decide se faltam dados.
    esclarecimento_modelo: bool = False
    # O classificador de esclarecimento raciocina antes de decidir (mais lento, menos falso positivo).
    esclarecimento_raciocinio: bool = False
    # Pergunta sem termo específico ("como funciona?") pede contexto antes da busca.
    esclarecer_vaga: bool = False
    # Resposta que só recusa ou só pede dados vira insufficient_context / needs_clarification.
    guardrails_texto: bool = False
    # Com guardrails_texto: refaz a busca ampliada (candidate_k 100, top_k 10) antes de aceitar a recusa.
    retry_recusa: bool = False
    # Pergunta sem norma citada ganha uma chamada ao modelo que deduz normas, artigos e consultas;
    # os achados entram nos candidatos do reranker.
    busca_planejada: bool = False
    # Acrescenta aviso listando norma/artigo citado que não está nas fontes entregues ao modelo.
    conferir_citacoes: bool = False
    # Peso dos sinônimos e siglas do glossário na busca esparsa; 0 desliga a expansão.
    peso_expansao: float = Field(default=0.5, ge=0, le=1, allow_inf_nan=False)
    # E-mails (separados por vírgula) com acesso a GET /rag/metricas; vazio: ninguém.
    admin_emails: str = ""
    citation_slots: int = Field(default=2, ge=0, le=10)
    score_threshold: float = Field(default=0.5, ge=-1, le=1, allow_inf_nan=False)
    qdrant_timeout: float = Field(default=5, gt=0, le=120, allow_inf_nan=False)
    ollama_timeout: float = Field(default=120, gt=0, le=600, allow_inf_nan=False)
    num_ctx: int = Field(default=8192, ge=8192, le=40960)
    num_predict: int = Field(default=1024, ge=64, le=1024)
    max_context_chars: int = Field(default=12000, ge=1, le=40960)
    reranker_url: HttpUrl | None = None
    reranker_timeout: float = Field(default=10, gt=0, le=120, allow_inf_nan=False)
    # Serviço próprio de embeddings (backend/embeddings). Vazio: embeddings pelo Ollama.
    embedding_url: HttpUrl | None = None
    embedding_timeout: float = Field(default=30, gt=0, le=120, allow_inf_nan=False)

    @field_validator("reranker_url", "frontend_url", "embedding_url", mode="before")
    @classmethod
    def optional_url(cls, value):
        return value or None

    @property
    def guide_vision_available(self) -> bool:
        return self.guide_vision_enabled and bool(self.deepseek_api_key.get_secret_value().strip())

    @model_validator(mode="after")
    def validate_llm_provider(self):
        if self.llm_provider != "ollama":
            chave = getattr(self, f"{self.llm_provider}_api_key")
            if not chave.get_secret_value():
                raise ValueError(f"Defina {self.llm_provider.upper()}_API_KEY para LLM_PROVIDER.")
        return self

    @model_validator(mode="after")
    def validate_embedding_dimensions(self):
        if self.embedding_model == "qwen3-embedding:0.6b" and self.embedding_dimensions != 1024:
            raise ValueError("qwen3-embedding:0.6b requires 1024 dimensions in this application")
        return self
