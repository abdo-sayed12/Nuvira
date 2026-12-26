"""Readiness must say why it is not ready."""

from backend import providers
from backend.retriever import FaissRetriever, RetrieverSettings


def test_ready_when_the_index_and_the_model_are_loaded():
    retriever = FaissRetriever(RetrieverSettings(embedding_model_name="x", index_dir="/nonexistent"))
    retriever.index = object()
    retriever._embedder = object()
    assert retriever.status() == "ready"


def test_reports_a_missing_index_rather_than_a_bare_false():
    retriever = FaissRetriever(RetrieverSettings(embedding_model_name="x", index_dir="/nonexistent"))
    retriever.load_error = "no index in /nonexistent"
    retriever.load_stage = "index"
    assert retriever.status() == "index_unavailable"


def test_reports_a_model_that_could_not_load():
    retriever = FaissRetriever(RetrieverSettings(embedding_model_name="x", index_dir="/nonexistent"))
    retriever.load_error = "ImportError: fastembed"
    retriever.load_stage = "model"
    assert retriever.status() == "embedding_model_unavailable"


def test_readiness_endpoint_names_the_reason(client, monkeypatch):
    monkeypatch.setattr(providers, "get_readiness_probe", lambda: (lambda: False))
    monkeypatch.setattr(providers, "readiness_reason", lambda: "index_unavailable")
    from backend.api import app

    app.dependency_overrides[providers.get_readiness_probe] = lambda: (lambda: False)
    try:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert "index_unavailable" in response.json()["detail"] or "not ready" in response.json()["detail"].lower()
    finally:
        app.dependency_overrides.pop(providers.get_readiness_probe, None)
