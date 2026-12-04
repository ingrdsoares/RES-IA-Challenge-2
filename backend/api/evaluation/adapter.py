import hashlib
import subprocess
from typing import Protocol
from urllib.parse import urlsplit, urlunsplit

from app.config import Settings
from app.models import LocalModels
from app.prompt_management import load_prompt
from app.rag import RagService
from app.vector_store import VectorStore


class RagClient(Protocol):
    def query(self, question: str): ...
    def metadata(self) -> dict: ...
    def close(self) -> None: ...


class InternalRagClient:
    def __init__(self, settings=None):
        self.settings = settings or Settings()
        self.service = RagService(
            self.settings, VectorStore(self.settings), LocalModels(self.settings)
        )

    def query(self, question):
        from app.schemas import QueryRequest

        return self.service.query(QueryRequest(question=question).question)

    def metadata(self):
        self.service.ready()
        config = self.settings.model_dump(mode="json")
        for key in ["qdrant_url", "ollama_url"]:
            url = urlsplit(config[key])
            config[key] = urlunsplit(
                (url.scheme, url.hostname + (f":{url.port}" if url.port else ""), url.path, "", "")
            )
        try:
            git_sha = subprocess.run(
                ["git", "rev-parse", "HEAD"], capture_output=True, text=True
            ).stdout.strip()
        except OSError:  # a imagem de avaliação não traz git
            git_sha = ""
        collection = self.service.store.client.get_collection(self.settings.collection_name)
        prompt = load_prompt("rag/answer")
        return {
            "settings": config,
            "git_sha": git_sha or "unavailable",
            "prompt_hash": hashlib.sha256(prompt.text.encode()).hexdigest(),
            "prompt_version": prompt.version,
            "collection": collection.config.model_dump(mode="json"),
            "points": self.service.store.count(),
            "models": self._models(),
        }

    def _models(self) -> list[dict]:
        # Mesma regra do check_models: o Ollama só é consultado quando gera ou faz embeddings.
        s = self.settings
        if s.llm_provider == "ollama" or not s.embedding_url:
            listed = self.service.models.client.list()
            return [{"model": m.model, "digest": m.digest} for m in listed.models]
        return [
            {"model": s.generation_model, "provider": s.llm_provider},
            {"model": s.embedding_model, "provider": "embedding_url"},
        ]

    def close(self):
        self.service.close()
