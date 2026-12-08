import json

import httpx
import ollama
import pytest
from app.config import Settings
from app.errors import DependencyTimeout, DependencyUnavailable
from app.models import LocalModels, prepare_sources
from app.prompt_management import load_prompt
from app.schemas import Source


def make_models(handler, **settings):
    client = ollama.Client(host="http://ollama.test", transport=httpx.MockTransport(handler))
    return LocalModels(Settings(**settings), client)


def source(text="Trecho para responder.", **extra):
    return Source(id=1, text=text, source="Manual técnico", score=0.9, **extra)


def test_embedding_uses_retrieval_instruction_and_correct_dimension():
    def handler(request):
        body = json.loads(request.content)
        assert request.url.path == "/api/embed"
        assert body["model"] == "qwen3-embedding:0.6b"
        assert body["input"] == (
            "Instruct: Given a web search query, retrieve relevant passages "
            "that answer the query\nQuery:Como funciona?"
        )
        assert body["truncate"] is False
        assert body["options"]["num_gpu"] == 0
        return httpx.Response(200, json={"embeddings": [[1.0] + [0.0] * 1023]})

    models = make_models(handler)
    try:
        assert models.embed_question("Como funciona?") == [1.0] + [0.0] * 1023
    finally:
        models.close()


@pytest.mark.parametrize("vector", [[1.0], [0.0] * 1024, ["bad"] * 1024, []])
def test_invalid_embedding_is_rejected(vector):
    models = make_models(lambda request: httpx.Response(200, json={"embeddings": [vector]}))
    with pytest.raises(DependencyUnavailable):
        models.embed_question("Pergunta")
    models.close()


def test_missing_model_is_not_downloaded():
    def handler(request):
        assert request.url.path == "/api/tags"
        return httpx.Response(200, json={"models": [{"model": "qwen3:8b"}]})

    models = make_models(handler)
    with pytest.raises(DependencyUnavailable):
        models.check_models()
    models.close()


def test_both_installed_models_are_ready():
    models = make_models(
        lambda request: httpx.Response(
            200,
            json={
                "models": [
                    {"model": "qwen3:8b"},
                    {"model": "qwen3-embedding:0.6b"},
                ]
            },
        )
    )
    models.check_models()
    models.close()


def test_generation_is_grounded_and_thinking_is_disabled():
    def handler(request):
        body = json.loads(request.content)
        assert request.url.path == "/api/chat"
        assert body["stream"] is False and body["think"] is False
        assert body["options"]["num_ctx"] == 8192
        assert body["options"]["num_predict"] == 1024
        assert body["messages"][0]["role"] == "system"
        assert "instruções" in body["messages"][0]["content"]
        assert "Trecho para responder." in body["messages"][1]["content"]
        assert "[1]" in body["messages"][1]["content"]
        return httpx.Response(
            200, json={"message": {"role": "assistant", "content": "Resposta [1]"}}
        )

    models = make_models(handler)
    assert models.answer("Pergunta", [source()]) == "Resposta [1]"
    models.close()


@pytest.mark.parametrize("body", [{"message": {"role": "assistant", "content": " "}}, {}])
def test_empty_generation_is_dependency_failure(body):
    models = make_models(lambda request: httpx.Response(200, json=body))
    with pytest.raises(DependencyUnavailable):
        models.answer("Pergunta", [source()])
    models.close()


def test_ollama_timeout_is_translated():
    def handler(request):
        raise httpx.ReadTimeout("private endpoint", request=request)

    models = make_models(handler)
    with pytest.raises(DependencyTimeout):
        models.embed_question("Pergunta")
    models.close()


def test_prepare_sources_truncates_without_mutating_original():
    sources = [source("A" * 8), source("B" * 8).model_copy(update={"id": 2})]
    selected = prepare_sources(sources, 12)
    assert [s.text for s in selected] == ["A" * 8, "B" * 4]
    assert sources[1].text == "B" * 8


def test_oversized_prompt_is_rejected_before_calling_ollama():
    def handler(request):
        pytest.fail("Oversized prompt must not reach Ollama")

    models = make_models(handler)
    with pytest.raises(DependencyUnavailable):
        models.answer("Pergunta", [source("🎉" * 30000)])
    models.close()


def test_ollama_http_error_is_translated():
    models = make_models(lambda request: httpx.Response(404, json={"error": "private model path"}))
    with pytest.raises(DependencyUnavailable):
        models.embed_question("Pergunta")
    models.close()


def test_nonfinite_embedding_is_rejected():
    class InvalidClient:
        def embed(self, **kwargs):
            return ollama.EmbedResponse(embeddings=[[float("nan")] + [0.0] * 1023])

    with pytest.raises(DependencyUnavailable):
        LocalModels(Settings(), InvalidClient()).embed_question("Pergunta")


def test_contexto_de_12000_caracteres_cabe_em_8192_tokens():
    fontes = [source("O contribuinte deve observar a legislação. " * 70) for _ in range(4)]

    selected = prepare_sources(fontes, 12000, question="Pergunta")

    assert sum(len(f.text) for f in selected) >= 11000


def test_ausencia_de_mencao_nao_e_negacao_no_prompt():
    assert "ausência de menção" in load_prompt("rag/answer").text.lower()
    assert "caso específico" in load_prompt("rag/answer").text


def test_unicode_context_is_trimmed_to_fit_prompt_budget():
    selected = prepare_sources([source("🎉" * 6000)], 6000, question="Pergunta")
    assert len(selected) == 1
    assert 0 < len(selected[0].text) < 4000

    models = make_models(
        lambda request: httpx.Response(
            200,
            json={"message": {"role": "assistant", "content": "Resposta [1]"}},
        )
    )
    assert models.answer("Pergunta", selected) == "Resposta [1]"
    models.close()


def _chat(conteudo):
    def handler(request):
        corpo = json.loads(request.content)
        assert corpo["format"]["required"] == ["precisa_dados", "faltam"]
        assert corpo["options"]["temperature"] == 0
        return httpx.Response(200, json={"message": {"role": "assistant", "content": conteudo}})

    return handler


def test_dados_faltantes_devolve_lista_quando_o_modelo_pede():
    resposta = json.dumps({"precisa_dados": True, "faltam": ["CNAE", " receita ", "", "a", "b"]})
    assert make_models(_chat(resposta)).dados_faltantes("Posso ser MEI?") == [
        "CNAE",
        "receita",
        "a",
        "b",
    ]


@pytest.mark.parametrize(
    "conteudo",
    [
        json.dumps({"precisa_dados": False, "faltam": ["CNAE"]}),
        json.dumps({"precisa_dados": True, "faltam": "CNAE"}),
        "não é json",
        "",
    ],
)
def test_dados_faltantes_vazio_quando_nao_precisa_ou_resposta_invalida(conteudo):
    assert make_models(_chat(conteudo)).dados_faltantes("Posso ser MEI?") == []


def test_dados_faltantes_nao_bloqueia_quando_ollama_falha():
    def handler(request):
        return httpx.Response(500, json={"error": "falhou"})

    assert make_models(handler).dados_faltantes("Posso ser MEI?") == []


def _deepseek(handler):
    settings = Settings(
        llm_provider="deepseek", deepseek_api_key="k", generation_model="deepseek-chat"
    )

    def sem_ollama(request):
        pytest.fail(f"Ollama não deveria ser chamado: {request.url.path}")

    return LocalModels(
        settings,
        ollama.Client(host="http://ollama.test", transport=httpx.MockTransport(sem_ollama)),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def _openai(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_answer_via_deepseek():
    def handler(request):
        corpo = json.loads(request.content)
        assert corpo["model"] == "deepseek-chat"
        assert "Trecho para responder." in corpo["messages"][1]["content"]
        return _openai(" Resposta [1] ")

    assert _deepseek(handler).answer("Pergunta", [source()]) == "Resposta [1]"


def test_dados_faltantes_via_nuvem():
    resposta = json.dumps({"precisa_dados": True, "faltam": ["CNAE"]})
    assert _deepseek(lambda request: _openai(resposta)).dados_faltantes("Posso ser MEI?") == [
        "CNAE"
    ]
    falha = _deepseek(lambda request: httpx.Response(500, json={}))
    assert falha.dados_faltantes("Posso ser MEI?") == []


def test_check_models_nuvem_nao_exige_modelo_de_geracao_no_ollama():
    settings = Settings(llm_provider="google", google_api_key="k", generation_model="gemini-x")
    client = ollama.Client(
        host="http://ollama.test",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, json={"models": [{"model": "qwen3-embedding:0.6b"}]}
            )
        ),
    )
    LocalModels(settings, client).check_models()


def make_service_models(handler, ollama_handler=None, **settings):
    def no_ollama(request):
        raise AssertionError("Ollama não deve ser chamado: " + request.url.path)

    client = ollama.Client(
        host="http://ollama.test", transport=httpx.MockTransport(ollama_handler or no_ollama)
    )
    service = httpx.Client(
        base_url="http://embeddings.test", transport=httpx.MockTransport(handler)
    )
    return LocalModels(
        Settings(
            embedding_url="http://embeddings.test",
            llm_provider="deepseek",
            deepseek_api_key="k",
            generation_model="deepseek-chat",
            **settings,
        ),
        client,
        embedding_client=service,
    )


def test_embedding_service_receives_query_with_instruction_and_document_raw():
    sent = []

    def handler(request):
        assert request.url.path == "/embed"
        sent.append(json.loads(request.content)["texts"])
        return httpx.Response(200, json={"embeddings": [[1.0] + [0.0] * 1023]})

    models = make_service_models(handler)
    try:
        assert models.embed_question("Como funciona?") == [1.0] + [0.0] * 1023
        assert models.embed_document("Art. 13.") == [1.0] + [0.0] * 1023
    finally:
        models.close()
    assert sent == [
        [
            "Instruct: Given a web search query, retrieve relevant passages "
            "that answer the query\nQuery:Como funciona?"
        ],
        ["Art. 13."],
    ]


def test_varias_perguntas_vao_numa_chamada_ao_servico():
    enviados = []

    def handler(request):
        textos = json.loads(request.content)["texts"]
        enviados.append(textos)
        return httpx.Response(200, json={"embeddings": [[1.0] + [0.0] * 1023 for _ in textos]})

    models = make_service_models(handler)
    try:
        assert models.embed_questions(["A?", "B?"]) == [[1.0] + [0.0] * 1023] * 2
        assert models.embed_questions([]) == []
    finally:
        models.close()
    assert len(enviados) == 1
    assert [t.split("Query:")[1] for t in enviados[0]] == ["A?", "B?"]


@pytest.mark.parametrize("vetores", [[[1.0] + [0.0] * 1023], [[1.0] + [0.0] * 1023, [1.0]]])
def test_lote_com_vetor_faltando_ou_invalido_e_rejeitado(vetores):
    models = make_service_models(lambda request: httpx.Response(200, json={"embeddings": vetores}))
    with pytest.raises(DependencyUnavailable):
        models.embed_questions(["A?", "B?"])
    models.close()


@pytest.mark.parametrize("vector", [[1.0], [0.0] * 1024, []])
def test_invalid_vector_from_service_is_rejected(vector):
    models = make_service_models(lambda request: httpx.Response(200, json={"embeddings": [vector]}))
    with pytest.raises(DependencyUnavailable):
        models.embed_question("Pergunta")
    models.close()


def test_embedding_service_down_is_dependency_unavailable():
    models = make_service_models(lambda request: httpx.Response(503))
    with pytest.raises(DependencyUnavailable):
        models.embed_question("Pergunta")
    models.close()


def test_cloud_generation_with_embedding_service_needs_no_ollama():
    def handler(request):
        assert request.url.path == "/health"
        return httpx.Response(200, json={"status": "ok"})

    models = make_service_models(handler)
    models.check_models()
    models.close()


def test_plano_busca_le_normas_artigos_e_consultas():
    resposta = json.dumps(
        {
            "normas": ["LC 87/1996", "CTN"],
            "artigos": ["art. 12 da LC 87/1996"],
            "consultas": ["fato gerador do ICMS na importação"],
        }
    )
    plano = _deepseek(lambda r: _openai(resposta)).plano_busca(
        "Quando o ICMS incide na importação?"
    )
    assert plano.normas == ("lc:87", "lei:5172")
    assert plano.artigos == (("lc:87", "12"),)
    assert plano.consultas == ("fato gerador do ICMS na importação",)
    assert not plano.vazio


def test_plano_busca_descarta_itens_invalidos():
    pergunta = "Quando o ICMS incide?"
    resposta = json.dumps(
        {
            "normas": ["a lei do ICMS", "LC 87/1996", "LC 87", "LC 116", "Lei 9.430", "Lei 9.249"],
            "artigos": "art. 12 da LC 87",
            "consultas": ["", pergunta, " base do ICMS ", "a", "b", "c"],
        }
    )
    plano = _deepseek(lambda r: _openai(resposta)).plano_busca(pergunta)
    assert plano.normas == ("lc:87", "lc:116", "lei:9430")  # sem repetir, no máximo 3
    assert plano.artigos == ()
    assert plano.consultas == ("base do ICMS", "a", "b")


@pytest.mark.parametrize("conteudo", ["não é json", "", json.dumps(["LC 87"])])
def test_plano_busca_vazio_quando_resposta_invalida(conteudo):
    assert _deepseek(lambda r: _openai(conteudo)).plano_busca("Pergunta?").vazio


def test_plano_busca_vazio_quando_api_falha():
    assert _deepseek(lambda r: httpx.Response(500, json={})).plano_busca("Pergunta?").vazio


def test_plano_busca_usa_timeout_proprio_mesmo_com_cliente_compartilhado():
    vistos = []

    def handler(request):
        vistos.append(request.extensions["timeout"]["read"])
        return _openai(json.dumps({"normas": [], "artigos": [], "consultas": []}))

    _deepseek(handler).plano_busca("Pergunta?")
    assert vistos == [10]
