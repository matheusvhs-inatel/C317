"""Login, recebimento e concorrência com as restrições reais das migrações (#40)."""

import hashlib
import os
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg
import pytest
from pwdlib import PasswordHash

from config import settings
from services import github_actions

CSV = b"periodo;visitantes\n2026-01;10\n"
PASSWORD = "senha-exclusiva-do-postgres-de-teste"


def test_integration_database_is_separate_from_connection_database(banco_pg):
    with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as connection_db:
        connection_name = connection_db.execute("SELECT current_database()").fetchone()[0]
    with psycopg.connect(banco_pg) as test_db:
        test_name = test_db.execute("SELECT current_database()").fetchone()[0]
    assert test_name.startswith("c317_api_test_") and test_name != connection_name


def send_upload(api, content=CSV, filename="fluxo.csv", headers=None):
    client, _, session_headers, _ = api
    return client.post(
        "/api/v1/admin/uploads",
        data={"tipo_dado": "fluxo"},
        files={"arquivo": (filename, content, "text/csv")},
        headers=session_headers if headers is None else headers,
    )


def record_counts(dsn):
    with psycopg.connect(dsn) as db:
        return db.execute("""SELECT (SELECT count(*) FROM app.upload),
            (SELECT count(*) FROM app.execucao_pipeline),
            (SELECT count(*) FROM app.auditoria)""").fetchone()


@pytest.fixture(scope="module")
def password_hash_pg():
    return PasswordHash.recommended().hash(PASSWORD)


@pytest.mark.parametrize("role", ["admin", "editor"])
def test_argon2_login_authorizes_upload_without_exposing_credentials(api_pg, password_hash_pg, role):
    client, dsn, _, _ = api_pg
    with psycopg.connect(dsn) as db:
        db.execute("UPDATE app.usuario SET senha_hash=%s, papel=%s", (password_hash_pg, role))
    response = client.post(
        "/api/v1/admin/login", json={"email": " GESTOR@example.org ", "senha": PASSWORD}
    )
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert set(response.json()) == {"access_token", "token_type", "expires_in"}
    assert response.json()["token_type"] == "bearer"
    assert PASSWORD not in response.text and password_hash_pg not in response.text
    headers = {"Authorization": "Bearer " + response.json()["access_token"]}
    session_response = client.get("/api/v1/admin/me", headers=headers)
    assert session_response.status_code == 200
    assert session_response.json() == {
        "id": 1, "nome": "Gestor de teste", "email": "gestor@example.org", "papel": role
    }
    assert send_upload(api_pg, headers=headers).status_code == 201
    # A dependência relê a conta no banco em cada requisição, mesmo com JWT ainda válido.
    with psycopg.connect(dsn) as db:
        db.execute("UPDATE app.usuario SET ativo=false")
    assert client.get("/api/v1/admin/me", headers=headers).status_code == 401
    assert record_counts(dsn) == (1, 0, 1)


@pytest.mark.parametrize("case", ["senha_incorreta", "email_inexistente", "inativo"])
def test_rejected_login_does_not_write_uploads_or_audit(api_pg, password_hash_pg, case):
    client, dsn, _, storage = api_pg
    with psycopg.connect(dsn) as db:
        db.execute(
            "UPDATE app.usuario SET senha_hash=%s, ativo=%s", (password_hash_pg, case != "inativo")
        )
    response = client.post("/api/v1/admin/login", json={
        "email": "outro@example.org" if case == "email_inexistente" else "gestor@example.org",
        "senha": "senha-errada" if case == "senha_incorreta" else PASSWORD,
    })
    assert response.status_code == 401
    assert response.json() == {"detail": "E-mail ou senha inválidos"}
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert storage.chamadas == [] and record_counts(dsn) == (0, 0, 0)


@pytest.mark.parametrize("path", ["uploads", "relatorios", "uploads/1/publicar"])
def test_admin_post_without_session_does_not_write_to_postgres(api_pg, path):
    client, dsn, _, storage = api_pg
    assert client.post(f"/api/v1/admin/{path}").status_code == 401
    assert storage.chamadas == [] and record_counts(dsn) == (0, 0, 0)


def test_valid_upload_persists_hash_and_audit_without_publication(api_pg):
    client, dsn, headers, storage = api_pg
    response = send_upload(api_pg)
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"
    payload = response.json()
    assert (payload["status"], payload["linhas_aceitas"], payload["linhas_rejeitadas"]) == (
        "em_revisao", 1, 0
    )
    assert payload["rejeicoes"] == []
    path = f"landing/fluxo/{payload['id']}__fluxo.csv"
    assert list(storage.objetos) == [path]
    csv_hash = hashlib.sha256(storage.objetos[path]).hexdigest()
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT usuario_id, hash_sha256, caminho_landing FROM app.upload").fetchone() == (
            1, csv_hash, path
        )
        actor, detail = db.execute(
            "SELECT usuario_id, detalhe FROM app.auditoria WHERE acao='recebeu' AND entidade='upload'"
        ).fetchone()
        assert actor == 1 and detail["sha256"] == csv_hash and detail["rejeicoes"] == []
        assert db.execute("SELECT count(*) FROM serving.serie").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM serving.versao").fetchone()[0] == 0
    result = client.get("/api/v1/admin/uploads", headers=headers)
    assert result.status_code == 200
    assert result.json()[0]["id"] == payload["id"]
    assert result.json()[0]["execucao_ativa"] is False
    assert client.get("/api/v1/series", params={"indicador": "visitantes"}).json() == []


@pytest.mark.parametrize("content", [
    b"", b"coluna_errada\n10\n", b"periodo;visitantes\n2026-01;erro\n",
    b"periodo;visitantes\n",
])
def test_invalid_upload_does_not_leave_rows_audit_or_objects(api_pg, content):
    _, dsn, _, storage = api_pg
    assert send_upload(api_pg, content).status_code == 422
    assert storage.chamadas == [] and record_counts(dsn) == (0, 0, 0)


def test_oversized_upload_does_not_write(api_pg, monkeypatch):
    _, dsn, _, storage = api_pg
    monkeypatch.setattr(settings, "upload_max_bytes", len(CSV) - 1)
    assert send_upload(api_pg).status_code == 413
    assert storage.chamadas == [] and record_counts(dsn) == (0, 0, 0)


def test_reupload_with_another_filename_respects_unique_hash(api_pg):
    _, dsn, _, storage = api_pg
    assert send_upload(api_pg).status_code == 201
    assert send_upload(api_pg, filename="outro-nome.csv").status_code == 409
    assert len(storage.objetos) == 1 and len(storage.chamadas) == 1
    assert record_counts(dsn) == (1, 0, 1)


def test_concurrent_uploads_with_same_hash_write_once(api_pg):
    _, dsn, _, storage = api_pg
    start = Barrier(2)

    def receive(_):
        start.wait(timeout=5)
        return send_upload(api_pg).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(receive, range(2)))
    assert sorted(results) == [201, 409]
    assert len(storage.objetos) == 1 and len(storage.chamadas) == 1
    assert record_counts(dsn) == (1, 0, 1)


def test_concurrent_publication_requests_lock_row_and_dispatch_once(api_pg, monkeypatch):
    client, dsn, headers, _ = api_pg
    upload_id = send_upload(api_pg).json()["id"]
    dispatches = []
    start = Barrier(2)

    def record_dispatch(identifier):
        # A execução precisa estar confirmada antes de qualquer chamada externa.
        assert record_counts(dsn) == (1, 1, 2)
        dispatches.append(identifier)

    monkeypatch.setattr(github_actions, "disparar", record_dispatch)

    def request_publication(_):
        start.wait(timeout=5)
        return client.post(f"/api/v1/admin/uploads/{upload_id}/publicar", headers=headers)

    with psycopg.connect(dsn) as lock_connection, ThreadPoolExecutor(max_workers=2) as executor:
        lock_connection.execute("SELECT id FROM app.upload WHERE id=%s FOR UPDATE", (upload_id,))
        futures = [executor.submit(request_publication, index) for index in range(2)]
        try:
            # Mantém a linha bloqueada até observar ambas as requisições esperando no banco.
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                with psycopg.connect(dsn) as observer:
                    waiting = observer.execute("""SELECT count(*) FROM pg_stat_activity
                        WHERE datname=current_database() AND wait_event_type='Lock'
                            AND query ILIKE '%%app.upload%%'""").fetchone()[0]
                if waiting == 2:
                    break
                time.sleep(0.01)
            assert waiting == 2, "As duas requisições devem aguardar a linha do upload"
        finally:
            lock_connection.commit()
        responses = [future.result(timeout=10) for future in futures]
    assert sorted(r.status_code for r in responses) == [202, 409]
    accepted = next(r for r in responses if r.status_code == 202)
    assert accepted.json()["modo"] == "workflow_dispatch"
    assert dispatches == [upload_id]
    assert record_counts(dsn) == (1, 1, 2)
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT status FROM app.upload").fetchone()[0] == "em_revisao"
        assert db.execute("SELECT status FROM app.execucao_pipeline").fetchone()[0] == "enfileirado"
        assert db.execute("SELECT count(*) FROM serving.versao").fetchone()[0] == 0


@pytest.mark.parametrize(("filters", "ids"), [
    ({}, [2, 1]), ({"ano": 2025}, [1]), ({"tag": "eventos"}, [2]),
    ({"ano": 2026, "tag": "turismo"}, [2]), ({"tag": "inexistente"}, []),
    ({"tag": "turismo' OR 1=1 --"}, []),
])
def test_report_filters_use_postgres_arrays(api_pg, filters, ids):
    client, dsn, _, _ = api_pg
    with psycopg.connect(dsn) as db:
        db.execute("""INSERT INTO serving.relatorio (id, numero, ano, titulo, tags, url_pdf) VALUES
            (1, 1, 2025, 'Relatório anterior', ARRAY['turismo'], 'relatorios/anterior.pdf'),
            (2, 1, 2026, 'Relatório atual', ARRAY['turismo', 'eventos'], 'relatorios/atual.pdf')""")
    response = client.get("/api/v1/relatorios", params=filters)
    assert response.status_code == 200
    assert [r["id"] for r in response.json()] == ids
    for report in response.json():
        assert set(report) == {"id", "numero", "ano", "titulo", "resumo", "tags"}
        assert "turismo" in report["tags"] and report["resumo"] is None
