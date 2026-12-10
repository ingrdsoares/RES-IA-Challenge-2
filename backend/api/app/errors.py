from contextlib import contextmanager

import httpx
import ollama
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse


class DependencyUnavailable(Exception):
    """A required service cannot complete the operation."""

    # Dependência que falhou ("qdrant", "llm"...); None quando a origem não foi marcada.
    dependency: str | None = None


class DependencyTimeout(DependencyUnavailable):
    """A required service exceeded its time budget."""


class CollectionIncompatible(DependencyUnavailable):
    """Existing collection cannot be queried using this configuration."""


class QueryBusy(DependencyUnavailable):
    """The single local generation slot is already occupied."""


def _erro(classe: type[DependencyUnavailable], mensagem: str, dependency: str):
    erro = classe(mensagem)
    erro.dependency = dependency
    return erro


@contextmanager
def dependency_errors(service: str, dependency: str):
    try:
        yield
    except DependencyUnavailable as exc:
        # Marca só o que não veio marcado: PromptUnavailable já traz a sua ("langfuse").
        if exc.dependency is None:
            exc.dependency = dependency
        raise
    except httpx.TimeoutException as exc:
        raise _erro(
            DependencyTimeout, f"Tempo de espera excedido: {service}.", dependency
        ) from exc
    except ResponseHandlingException as exc:
        if isinstance(exc.source, httpx.TimeoutException):
            raise _erro(
                DependencyTimeout, f"Tempo de espera excedido: {service}.", dependency
            ) from exc
        raise _erro(DependencyUnavailable, f"Serviço indisponível: {service}.", dependency) from exc
    except (
        httpx.HTTPError,
        UnexpectedResponse,
        ollama.ResponseError,
        ConnectionError,
        ValueError,
    ) as exc:
        raise _erro(
            DependencyUnavailable, f"Não foi possível consultar {service}.", dependency
        ) from exc
