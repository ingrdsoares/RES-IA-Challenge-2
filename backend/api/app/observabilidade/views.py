"""Views do esquema observabilidade, lidas pelo Grafana. Nenhuma expõe identificador, e-mail,
conteúdo nem JSON de payload/result/context/usage (LGPD)."""

from sqlalchemy import text

VIEWS: dict[str, str] = {
    "observabilidade.rag_consultas": """
        SELECT created_at, status, latency_ms, sources, collection
        FROM rag_consultas
    """,
    "observabilidade.rag_avaliacoes": """
        SELECT created_at, useful, reason
        FROM rag_avaliacoes
    """,
    "observabilidade.operacoes": """
        SELECT
            o.created_at,
            o.started_at,
            o.finished_at,
            o.kind,
            o.status,
            o.attempts,
            o.error,
            EXISTS (
                SELECT 1 FROM agent_runs r
                WHERE r.operation_id = o.id AND r.confirmations > 0
            ) AS com_esclarecimento
        FROM operations o
    """,
    "observabilidade.etapas_agente": """
        SELECT
            s.created_at,
            s.started_at,
            s.finished_at,
            s.name,
            s.status,
            s.attempts,
            s.error,
            s.model,
            s.prompt_version,
            (s.usage->>'input_tokens')::int AS tokens_entrada,
            (s.usage->>'output_tokens')::int AS tokens_saida
        FROM agent_steps s
    """,
}


def criar_views(conn) -> None:
    """Cria o esquema e as views; idempotente. Não concede permissão: isso é do serviço de init."""
    conn.execute(text("CREATE SCHEMA IF NOT EXISTS observabilidade"))
    for nome, consulta in VIEWS.items():
        conn.execute(text(f"CREATE OR REPLACE VIEW {nome} AS {consulta}"))
