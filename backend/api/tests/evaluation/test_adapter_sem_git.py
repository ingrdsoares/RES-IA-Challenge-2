from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.config import Settings
from evaluation.adapter import InternalRagClient


def test_metadata_sem_git_registra_unavailable():
    client = InternalRagClient.__new__(InternalRagClient)
    client.settings = Settings()
    client.service = MagicMock()
    client.service.store.count.return_value = 1
    client.service.store.client.get_collection.return_value = SimpleNamespace(
        config=SimpleNamespace(model_dump=lambda mode: {})
    )
    client.service.models.client.list.return_value = SimpleNamespace(models=[])

    with patch("evaluation.adapter.subprocess.run", side_effect=FileNotFoundError("git")):
        assert client.metadata()["git_sha"] == "unavailable"


def test_metadata_sem_ollama_registra_modelos_configurados():
    # DeepSeek + serviço de embeddings: o Ollama não está no ar e não pode ser consultado.
    client = InternalRagClient.__new__(InternalRagClient)
    client.settings = Settings(
        llm_provider="deepseek",
        generation_model="deepseek-chat",
        deepseek_api_key="x",
        embedding_url="http://embeddings:8080",
    )
    client.service = MagicMock()
    client.service.store.count.return_value = 1
    client.service.store.client.get_collection.return_value = SimpleNamespace(
        config=SimpleNamespace(model_dump=lambda mode: {})
    )
    client.service.models.client.list.side_effect = ConnectionError("Ollama fora")
    prompt = SimpleNamespace(text="p", version=1)

    with patch("evaluation.adapter.load_prompt", return_value=prompt):
        modelos = client.metadata()["models"]

    client.service.models.client.list.assert_not_called()
    assert {"model": "deepseek-chat", "provider": "deepseek"} in modelos
    assert {"model": "qwen3-embedding:0.6b", "provider": "embedding_url"} in modelos
