import pytest

import config


@pytest.fixture(autouse=True)
def _kb_backend_memoria(monkeypatch):
    """Os testes não dependem do KB_BACKEND do .env: o v1 em memória é o padrão; o teste do v2 liga o qdrant."""
    monkeypatch.setattr(config, "KB_BACKEND", "memoria")
