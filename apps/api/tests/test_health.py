"""Confirma que a API responde sem depender do banco de dados."""

from fastapi.testclient import TestClient

from main import app


def test_health() -> None:
    resposta = TestClient(app).get("/health")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}
