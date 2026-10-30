"""Contrato e controles de acesso do painel, sem usar o banco compartilhado."""

from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from unittest.mock import MagicMock, Mock

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from pwdlib import PasswordHash
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from config import Settings, settings
from database import get_db
from dependencies import exigir_admin
from main import app
from models.usuario import Usuario
from models.login_limits import LoginLimit
from routers import admin
from schemas.auth import UsuarioNovo
from scripts import criar_usuario as comando
from services import auth

SENHA = "senha-exclusiva-dos-testes"


@pytest.fixture(scope="module")
def hash_senha():
    return PasswordHash.recommended().hash(SENHA)


@pytest.fixture
def api_auth(monkeypatch, hash_senha):
    monkeypatch.setattr(settings, "jwt_secret", SecretStr(token_urlsafe(48)))
    monkeypatch.setattr(settings, "jwt_expire_minutes", 30)
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    with engine.begin() as db:
        db.exec_driver_sql("ATTACH DATABASE ':memory:' AS app")
    Usuario.__table__.create(engine)
    LoginLimit.__table__.create(engine)
    with Session(engine) as db:
        db.add_all(
            [
                Usuario(
                    id=1,
                    nome="Admin",
                    email="admin@example.org",
                    senha_hash=hash_senha,
                    papel="admin",
                    ativo=True,
                ),
                Usuario(
                    id=2,
                    nome="Editor",
                    email="editor@example.org",
                    senha_hash=hash_senha,
                    papel="editor",
                    ativo=True,
                ),
                Usuario(
                    id=3,
                    nome="Inativo",
                    email="inativo@example.org",
                    senha_hash=hash_senha,
                    papel="admin",
                    ativo=False,
                ),
            ]
        )
        db.commit()

    def get_test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    # Uma ação restrita só existe neste app de teste; o router real continua protegendo /me.
    app_restrito = FastAPI()
    app_restrito.include_router(admin.router, prefix="/api/v1/admin")
    app_restrito.dependency_overrides[get_db] = get_test_db

    @app_restrito.get("/restrito", dependencies=[Depends(exigir_admin)])
    def restrito():
        return {"ok": True}

    try:
        with TestClient(app) as client, TestClient(app_restrito) as restrito_client:
            yield client, engine, restrito_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def entrar(client, email="admin@example.org"):
    resposta = client.post("/api/v1/admin/login", json={"email": email, "senha": SENHA})
    assert resposta.status_code == 200
    return {"Authorization": "Bearer " + resposta.json()["access_token"]}


def test_login_emite_jwt_e_consulta_sessao_sem_expor_hash(api_auth):
    client, _, _ = api_auth
    resposta = client.post(
        "/api/v1/admin/login", json={"email": " ADMIN@example.org ", "senha": SENHA}
    )
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"
    assert resposta.headers["Pragma"] == "no-cache"
    token = resposta.json()
    assert set(token) == {"access_token", "token_type", "expires_in"}
    assert token["token_type"] == "bearer"
    assert token["expires_in"] == 1800
    dados = jwt.decode(
        token["access_token"],
        auth.chave_jwt(),
        algorithms=["HS256"],
        issuer=auth.EMISSOR,
        audience=auth.DESTINATARIO,
    )
    assert dados["sub"] == "1"
    assert dados["exp"] - dados["iat"] == 1800
    assert "email" not in dados and "papel" not in dados
    sessao = client.get(
        "/api/v1/admin/me", headers={"Authorization": "Bearer " + token["access_token"]}
    )
    assert sessao.status_code == 200
    assert sessao.json() == {
        "id": 1,
        "nome": "Admin",
        "email": "admin@example.org",
        "papel": "admin",
    }
    assert sessao.headers["Cache-Control"] == "no-store"
    assert SENHA not in resposta.text + sessao.text
    assert "senha_hash" not in sessao.json()


@pytest.mark.parametrize(
    "email,senha",
    [
        ("admin@example.org", "incorreta"),
        ("nao-existe@example.org", SENHA),
        ("inativo@example.org", SENHA),
    ],
)
def test_credenciais_invalidas_nao_revelam_se_usuario_existe(api_auth, email, senha):
    client, _, _ = api_auth
    resposta = client.post("/api/v1/admin/login", json={"email": email, "senha": senha})
    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "E-mail ou senha inválidos"}
    assert resposta.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic abc"},
        {"Authorization": "Bearer token-invalido"},
    ],
)
def test_rota_admin_rejeita_acesso_sem_bearer_valido(api_auth, headers):
    client, _, _ = api_auth
    resposta = client.get("/api/v1/admin/me", headers=headers)
    assert resposta.status_code == 401
    assert resposta.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "alteracao",
    [
        "expirado",
        "assinatura",
        "algoritmo",
        "sem_exp",
        "sem_sub",
        "sem_iat",
        "emissor",
        "destinatario",
        "sub_invalido",
        "sub_inexistente",
        "sub_grande",
    ],
)
def test_jwt_invalido_e_rejeitado(api_auth, alteracao):
    client, _, _ = api_auth
    agora = datetime.now(timezone.utc)
    dados = {
        "sub": "1",
        "iat": agora,
        "exp": agora + timedelta(minutes=30),
        "iss": auth.EMISSOR,
        "aud": auth.DESTINATARIO,
    }
    chave, algoritmo = auth.chave_jwt(), "HS256"
    if alteracao == "expirado":
        dados["iat"] = agora - timedelta(hours=1)
        dados["exp"] = agora - timedelta(minutes=1)
    elif alteracao == "assinatura":
        chave = token_urlsafe(48)
    elif alteracao == "algoritmo":
        algoritmo = "HS384"
    elif alteracao.startswith("sem_"):
        dados.pop(alteracao.removeprefix("sem_"))
    elif alteracao == "emissor":
        dados["iss"] = "outro-emissor"
    elif alteracao == "destinatario":
        dados["aud"] = "outro-servico"
    elif alteracao == "sub_invalido":
        dados["sub"] = "nao-e-numero"
    elif alteracao == "sub_inexistente":
        dados["sub"] = "999"
    elif alteracao == "sub_grande":
        dados["sub"] = "99999999999999999999999999999"
    token = jwt.encode(dados, chave, algorithm=algoritmo)
    resposta = client.get(
        "/api/v1/admin/me", headers={"Authorization": "Bearer " + token}
    )
    assert resposta.status_code == 401


def test_papeis_e_alteracao_de_permissao_sem_esperar_expiracao(api_auth):
    client, engine, restrito = api_auth
    headers_admin = entrar(client)
    headers_editor = entrar(client, "editor@example.org")
    assert client.get("/api/v1/admin/me", headers=headers_editor).status_code == 200
    assert restrito.get("/restrito", headers=headers_editor).status_code == 403
    assert restrito.get("/restrito", headers=headers_admin).status_code == 200
    with Session(engine) as db:
        db.get(Usuario, 1).papel = "editor"
        db.commit()
    assert restrito.get("/restrito", headers=headers_admin).status_code == 403


def test_desativacao_invalida_token_ja_emitido(api_auth):
    client, engine, _ = api_auth
    headers = entrar(client)
    with Session(engine) as db:
        db.get(Usuario, 1).ativo = False
        db.commit()
    assert client.get("/api/v1/admin/me", headers=headers).status_code == 401


def test_hash_invalido_nao_causa_erro_interno(api_auth):
    client, engine, _ = api_auth
    with Session(engine) as db:
        db.get(Usuario, 1).senha_hash = "hash-invalido"
        db.commit()
    resposta = client.post(
        "/api/v1/admin/login", json={"email": "admin@example.org", "senha": SENHA}
    )
    assert resposta.status_code == 401


def test_sem_chave_falha_fechada_e_health_permanece_publico(api_auth, monkeypatch):
    client, _, _ = api_auth
    headers = entrar(client)
    monkeypatch.setattr(settings, "jwt_secret", SecretStr(""))
    assert (
        client.post(
            "/api/v1/admin/login", json={"email": "admin@example.org", "senha": SENHA}
        ).status_code
        == 503
    )
    assert client.get("/api/v1/admin/me", headers=headers).status_code == 503
    assert client.get("/api/v1/admin/me").status_code == 401
    assert client.get("/health").json() == {"status": "ok"}


def test_configuracao_rejeita_chave_curta_e_expiracao_invalida():
    for configuracao in (
        {"jwt_secret": "curta"},
        {"jwt_expire_minutes": 0},
        {"jwt_expire_minutes": 121},
    ):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **configuracao)


def test_openapi_exige_bearer_apenas_no_painel(api_auth):
    client, _, _ = api_auth
    contrato = client.get("/openapi.json").json()
    for caminho, operacoes in contrato["paths"].items():
        for operacao in operacoes.values():
            if caminho.startswith("/api/v1/admin/") and not caminho.endswith("/login"):
                assert operacao["security"] == [{"SessaoAdmin": []}]
            else:
                assert not operacao.get("security")
    assert {"200", "401", "422", "503"} <= set(
        contrato["paths"]["/api/v1/admin/login"]["post"]["responses"]
    )
    assert {"200", "401", "403", "503"} <= set(
        contrato["paths"]["/api/v1/admin/me"]["get"]["responses"]
    )


def test_comando_cria_usuario_argon2_sem_expor_senha(api_auth, monkeypatch, capsys):
    _, engine, _ = api_auth
    monkeypatch.setattr(
        "sys.argv",
        [
            "criar_usuario.py",
            "--nome",
            "Primeiro Gestor",
            "--email",
            " NOVO@example.org ",
            "--papel",
            "admin",
        ],
    )
    monkeypatch.setattr(comando.getpass, "getpass", Mock(side_effect=[SENHA, SENHA]))
    monkeypatch.setattr(comando, "SessionLocal", lambda: Session(engine))
    assert comando.main() == 0
    with Session(engine) as db:
        usuario = db.scalar(select(Usuario).where(Usuario.email == "novo@example.org"))
        assert usuario.nome == "Primeiro Gestor" and usuario.papel == "admin"
        assert usuario.senha_hash.startswith("$argon2id$")
        assert PasswordHash.recommended().verify(SENHA, usuario.senha_hash)
    saida = capsys.readouterr()
    assert SENHA not in saida.out + saida.err


@pytest.mark.parametrize("tamanho", [0, 11, 1025])
def test_comando_rejeita_senha_invalida_sem_criar_usuario(
    api_auth, monkeypatch, capsys, tamanho
):
    _, engine, _ = api_auth
    monkeypatch.setattr(
        "sys.argv",
        [
            "criar_usuario.py",
            "--nome",
            "Novo",
            "--email",
            "novo@example.org",
        ],
    )
    senha = "x" * tamanho
    monkeypatch.setattr(comando.getpass, "getpass", Mock(side_effect=[senha, senha]))
    sessao = Mock()
    monkeypatch.setattr(comando, "SessionLocal", sessao)
    assert comando.main() == 2
    sessao.assert_not_called()
    saida = capsys.readouterr()
    assert (
        f"Senha inválida: use de 12 a 1024 caracteres (recebidos: {tamanho})."
        in saida.err
    )
    if senha:
        assert senha not in saida.out + saida.err
    with Session(engine) as db:
        assert (
            db.scalar(select(Usuario).where(Usuario.email == "novo@example.org"))
            is None
        )


def test_comando_rejeita_senhas_divergentes(api_auth, monkeypatch, capsys):
    _, _, _ = api_auth
    monkeypatch.setattr(
        "sys.argv",
        [
            "criar_usuario.py",
            "--nome",
            "Novo",
            "--email",
            "novo@example.org",
        ],
    )
    monkeypatch.setattr(comando.getpass, "getpass", Mock(side_effect=[SENHA, "x"]))
    sessao = Mock()
    monkeypatch.setattr(comando, "SessionLocal", sessao)
    assert comando.main() == 2
    sessao.assert_not_called()
    assert "As senhas não conferem." in capsys.readouterr().err


@pytest.mark.parametrize(
    "nome,email,mensagem",
    [
        ("", "novo@example.org", "Nome inválido: informe de 1 a 200 caracteres."),
        ("   ", "novo@example.org", "Nome inválido: informe de 1 a 200 caracteres."),
        (
            "Novo",
            SENHA + ".local",
            "E-mail inválido: informe um endereço válido com até 254 caracteres.",
        ),
        (
            "Novo",
            "a" * 250 + "@x.io",
            "E-mail inválido: informe um endereço válido com até 254 caracteres.",
        ),
    ],
)
def test_comando_rejeita_campos_invalidos_sem_criar_usuario(
    api_auth, monkeypatch, capsys, nome, email, mensagem
):
    _, engine, _ = api_auth
    monkeypatch.setattr(
        "sys.argv", ["criar_usuario.py", "--nome", nome, "--email", email]
    )
    monkeypatch.setattr(comando.getpass, "getpass", Mock(side_effect=[SENHA, SENHA]))
    sessao = Mock()
    monkeypatch.setattr(comando, "SessionLocal", sessao)
    assert comando.main() == 2
    sessao.assert_not_called()
    saida = capsys.readouterr()
    assert mensagem in saida.err
    # O valor digitado nunca é ecoado — inclusive um campo com senha embutida.
    assert SENHA not in saida.out + saida.err
    if nome.strip():
        assert nome not in saida.err
    assert email not in saida.err
    with Session(engine) as db:
        # Seguem só os usuários semeados pela fixture; nada foi criado.
        assert len(db.scalars(select(Usuario)).all()) == 3


@pytest.mark.parametrize("tamanho", [12, 1024])
def test_comando_aceita_senhas_no_limite(api_auth, monkeypatch, capsys, tamanho):
    _, engine, _ = api_auth
    monkeypatch.setattr(
        "sys.argv",
        [
            "criar_usuario.py",
            "--nome",
            "Novo",
            "--email",
            "novo@example.org",
        ],
    )
    senha = "x" * tamanho
    monkeypatch.setattr(comando.getpass, "getpass", Mock(side_effect=[senha, senha]))
    sessao = MagicMock()
    monkeypatch.setattr(comando, "SessionLocal", sessao)
    criar = Mock()
    monkeypatch.setattr(comando, "criar_usuario", criar)
    assert comando.main() == 0
    criar.assert_called_once()
    saida = capsys.readouterr()
    assert "Usuário criado com sucesso." in saida.out
    assert senha not in saida.out + saida.err


def test_comando_nao_sobrescreve_usuario_existente(api_auth, monkeypatch, capsys):
    _, engine, _ = api_auth
    monkeypatch.setattr(
        "sys.argv",
        [
            "criar_usuario.py",
            "--nome",
            "Outro",
            "--email",
            "admin@example.org",
        ],
    )
    monkeypatch.setattr(comando.getpass, "getpass", Mock(side_effect=[SENHA, SENHA]))
    monkeypatch.setattr(comando, "SessionLocal", lambda: Session(engine))
    assert comando.main() == 2
    assert "Já existe" in capsys.readouterr().err
    with Session(engine) as db:
        assert db.get(Usuario, 1).nome == "Admin"


def test_criacao_normaliza_identidade_e_valida_papel():
    with pytest.raises(ValidationError):
        UsuarioNovo(nome="  ", email="pessoa@example.org", senha=SENHA)
    with pytest.raises(ValidationError):
        UsuarioNovo(
            nome="Pessoa", email="pessoa@example.org", senha=SENHA, papel="visitante"
        )


@pytest.mark.parametrize("email", ["admin@example.org", "inexistente@example.org"])
def test_login_429_generico_e_retry_after(api_auth, monkeypatch, email):
    client, _, _ = api_auth
    monkeypatch.setattr(settings, "login_account_limit", 2)
    monkeypatch.setattr(settings, "login_origin_limit", 30)
    for _ in range(2):
        assert client.post("/api/v1/admin/login", json={"email":email,"senha":"errada"}).status_code == 401
    resposta = client.post("/api/v1/admin/login", json={"email":email,"senha":"errada"}, headers={"X-Forwarded-For":"198.51.100.99"})
    assert resposta.status_code == 429
    assert 1 <= int(resposta.headers["Retry-After"]) <= settings.login_window_seconds
    assert resposta.json() == {"detail":"Muitas tentativas. Tente novamente mais tarde."}
