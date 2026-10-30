"""Login, recebimento e concorrência com as restrições reais das migrações (#40)."""

import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import psycopg
import pytest
from pwdlib import PasswordHash

from config import settings
from services import github_actions

CSV = b"periodo;visitantes\n2026-01;10\n"
SENHA = "senha-exclusiva-do-postgres-de-teste"


def enviar(api, conteudo=CSV, nome="fluxo.csv", headers=None):
    client, _, sessao, _ = api
    return client.post(
        "/api/v1/admin/uploads",
        data={"tipo_dado": "fluxo"},
        files={"arquivo": (nome, conteudo, "text/csv")},
        headers=sessao if headers is None else headers,
    )


def contagens(dsn):
    with psycopg.connect(dsn) as db:
        return db.execute("""SELECT (SELECT count(*) FROM app.upload),
            (SELECT count(*) FROM app.execucao_pipeline),
            (SELECT count(*) FROM app.auditoria)""").fetchone()


@pytest.fixture(scope="module")
def senha_hash_pg():
    return PasswordHash.recommended().hash(SENHA)


@pytest.mark.parametrize("papel", ["admin", "editor"])
def test_login_argon2_autoriza_upload_sem_expor_credenciais(api_pg, senha_hash_pg, papel):
    client, dsn, _, _ = api_pg
    with psycopg.connect(dsn) as db:
        db.execute("UPDATE app.usuario SET senha_hash=%s, papel=%s", (senha_hash_pg, papel))
    resposta = client.post(
        "/api/v1/admin/login", json={"email": " GESTOR@example.org ", "senha": SENHA}
    )
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"
    assert set(resposta.json()) == {"access_token", "token_type", "expires_in"}
    assert resposta.json()["token_type"] == "bearer"
    assert SENHA not in resposta.text and senha_hash_pg not in resposta.text
    headers = {"Authorization": "Bearer " + resposta.json()["access_token"]}
    sessao = client.get("/api/v1/admin/me", headers=headers)
    assert sessao.status_code == 200
    assert sessao.json() == {
        "id": 1, "nome": "Gestor de teste", "email": "gestor@example.org", "papel": papel
    }
    assert enviar(api_pg, headers=headers).status_code == 201
    # A dependência relê a conta no banco em cada requisição, mesmo com JWT ainda válido.
    with psycopg.connect(dsn) as db:
        db.execute("UPDATE app.usuario SET ativo=false")
    assert client.get("/api/v1/admin/me", headers=headers).status_code == 401
    assert contagens(dsn) == (1, 0, 1)


@pytest.mark.parametrize("caso", ["senha_incorreta", "email_inexistente", "inativo"])
def test_login_rejeitado_nao_cria_upload_nem_auditoria(api_pg, senha_hash_pg, caso):
    client, dsn, _, storage = api_pg
    with psycopg.connect(dsn) as db:
        db.execute(
            "UPDATE app.usuario SET senha_hash=%s, ativo=%s", (senha_hash_pg, caso != "inativo")
        )
    resposta = client.post("/api/v1/admin/login", json={
        "email": "outro@example.org" if caso == "email_inexistente" else "gestor@example.org",
        "senha": "senha-errada" if caso == "senha_incorreta" else SENHA,
    })
    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "E-mail ou senha inválidos"}
    assert resposta.headers["WWW-Authenticate"] == "Bearer"
    assert storage.chamadas == [] and contagens(dsn) == (0, 0, 0)


@pytest.mark.parametrize("caminho", ["uploads", "relatorios", "uploads/1/publicar"])
def test_post_admin_sem_sessao_nao_grava_no_postgres(api_pg, caminho):
    client, dsn, _, storage = api_pg
    assert client.post(f"/api/v1/admin/{caminho}").status_code == 401
    assert storage.chamadas == [] and contagens(dsn) == (0, 0, 0)


def test_upload_valido_persiste_hash_e_auditoria_mas_nao_publica(api_pg):
    client, dsn, headers, storage = api_pg
    resposta = enviar(api_pg)
    assert resposta.status_code == 201
    assert resposta.headers["Cache-Control"] == "no-store"
    corpo = resposta.json()
    assert (corpo["status"], corpo["linhas_aceitas"], corpo["linhas_rejeitadas"]) == (
        "em_revisao", 1, 0
    )
    assert corpo["rejeicoes"] == []
    caminho = f"landing/fluxo/{corpo['id']}__fluxo.csv"
    assert list(storage.objetos) == [caminho]
    hash_csv = hashlib.sha256(storage.objetos[caminho]).hexdigest()
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT usuario_id, hash_sha256, caminho_landing FROM app.upload").fetchone() == (
            1, hash_csv, caminho
        )
        ator, detalhe = db.execute(
            "SELECT usuario_id, detalhe FROM app.auditoria WHERE acao='recebeu' AND entidade='upload'"
        ).fetchone()
        assert ator == 1 and detalhe["sha256"] == hash_csv and detalhe["rejeicoes"] == []
        assert db.execute("SELECT count(*) FROM serving.serie").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM serving.versao").fetchone()[0] == 0
    consulta = client.get("/api/v1/admin/uploads", headers=headers)
    assert consulta.status_code == 200
    assert consulta.json()[0]["id"] == corpo["id"]
    assert consulta.json()[0]["execucao_ativa"] is False
    assert client.get("/api/v1/series", params={"indicador": "visitantes"}).json() == []


@pytest.mark.parametrize("conteudo", [
    b"", b"coluna_errada\n10\n", b"periodo;visitantes\n2026-01;erro\n",
    b"periodo;visitantes\n",
])
def test_upload_invalido_nao_deixa_registro_auditoria_ou_objeto(api_pg, conteudo):
    _, dsn, _, storage = api_pg
    assert enviar(api_pg, conteudo).status_code == 422
    assert storage.chamadas == [] and contagens(dsn) == (0, 0, 0)


def test_upload_acima_do_limite_nao_grava(api_pg, monkeypatch):
    _, dsn, _, storage = api_pg
    monkeypatch.setattr(settings, "upload_max_bytes", len(CSV) - 1)
    assert enviar(api_pg).status_code == 413
    assert storage.chamadas == [] and contagens(dsn) == (0, 0, 0)


def test_reenvio_com_outro_nome_respeita_hash_unico(api_pg):
    _, dsn, _, storage = api_pg
    assert enviar(api_pg).status_code == 201
    assert enviar(api_pg, nome="outro-nome.csv").status_code == 409
    assert len(storage.objetos) == 1 and len(storage.chamadas) == 1
    assert contagens(dsn) == (1, 0, 1)


def test_recebimentos_concorrentes_do_mesmo_hash_gravam_uma_vez(api_pg):
    _, dsn, _, storage = api_pg
    inicio = Barrier(2)

    def receber(_):
        inicio.wait(timeout=5)
        return enviar(api_pg).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(executor.map(receber, range(2)))
    assert sorted(resultados) == [201, 409]
    assert len(storage.objetos) == 1 and len(storage.chamadas) == 1
    assert contagens(dsn) == (1, 0, 1)


def test_publicacoes_concorrentes_bloqueiam_linha_e_disparam_uma_vez(api_pg, monkeypatch):
    client, dsn, headers, _ = api_pg
    upload_id = enviar(api_pg).json()["id"]
    disparos = []
    inicio = Barrier(2)

    def disparar(identificador):
        # A execução precisa estar confirmada antes de qualquer chamada externa.
        assert contagens(dsn) == (1, 1, 2)
        disparos.append(identificador)

    monkeypatch.setattr(github_actions, "disparar", disparar)

    def solicitar(_):
        inicio.wait(timeout=5)
        return client.post(f"/api/v1/admin/uploads/{upload_id}/publicar", headers=headers)

    with psycopg.connect(dsn) as trava, ThreadPoolExecutor(max_workers=2) as executor:
        trava.execute("SELECT id FROM app.upload WHERE id=%s FOR UPDATE", (upload_id,))
        tarefas = [executor.submit(solicitar, indice) for indice in range(2)]
        try:
            # Mantém a linha bloqueada até observar ambas as requisições esperando no banco.
            limite = time.monotonic() + 5
            while time.monotonic() < limite:
                with psycopg.connect(dsn) as observador:
                    esperando = observador.execute("""SELECT count(*) FROM pg_stat_activity
                        WHERE datname=current_database() AND wait_event_type='Lock'
                            AND query ILIKE '%%app.upload%%'""").fetchone()[0]
                if esperando == 2:
                    break
                time.sleep(0.01)
            assert esperando == 2, "As duas requisições devem aguardar a linha do upload"
        finally:
            trava.commit()
        respostas = [tarefa.result(timeout=10) for tarefa in tarefas]
    assert sorted(r.status_code for r in respostas) == [202, 409]
    aceita = next(r for r in respostas if r.status_code == 202)
    assert aceita.json()["modo"] == "workflow_dispatch"
    assert disparos == [upload_id]
    assert contagens(dsn) == (1, 1, 2)
    with psycopg.connect(dsn) as db:
        assert db.execute("SELECT status FROM app.upload").fetchone()[0] == "em_revisao"
        assert db.execute("SELECT status FROM app.execucao_pipeline").fetchone()[0] == "enfileirado"
        assert db.execute("SELECT count(*) FROM serving.versao").fetchone()[0] == 0


@pytest.mark.parametrize(("filtros", "ids"), [
    ({}, [2, 1]), ({"ano": 2025}, [1]), ({"tag": "eventos"}, [2]),
    ({"ano": 2026, "tag": "turismo"}, [2]), ({"tag": "inexistente"}, []),
    ({"tag": "turismo' OR 1=1 --"}, []),
])
def test_filtros_de_relatorios_com_array_postgres(api_pg, filtros, ids):
    client, dsn, _, _ = api_pg
    with psycopg.connect(dsn) as db:
        db.execute("""INSERT INTO serving.relatorio (id, numero, ano, titulo, tags, url_pdf) VALUES
            (1, 1, 2025, 'Relatório anterior', ARRAY['turismo'], 'relatorios/anterior.pdf'),
            (2, 1, 2026, 'Relatório atual', ARRAY['turismo', 'eventos'], 'relatorios/atual.pdf')""")
    resposta = client.get("/api/v1/relatorios", params=filtros)
    assert resposta.status_code == 200
    assert [r["id"] for r in resposta.json()] == ids
    for relatorio in resposta.json():
        assert set(relatorio) == {"id", "numero", "ano", "titulo", "resumo", "tags"}
        assert "turismo" in relatorio["tags"] and relatorio["resumo"] is None
