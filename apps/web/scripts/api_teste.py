"""API FastAPI real para o E2E do formulário de relatórios (#35).

Sobe o `main.app` de verdade, mas com SQLite em memória (schema `app`), usuários
de teste com senha Argon2, Storage substituído por um stub local e duas rotas de
controle `/_teste/*` para provocar 403 e 413 reais. Nunca toca banco, Storage ou
rede compartilhados.

Uso (a partir de apps/web/scripts):
    ../../api/.venv/bin/python api_teste.py --porta 8123 --cors http://127.0.0.1:3018
"""

import argparse
import sys
from pathlib import Path
from secrets import token_urlsafe
from typing import Annotated

RAIZ_API = Path(__file__).resolve().parents[2] / "api"
sys.path.insert(0, str(RAIZ_API))

parser = argparse.ArgumentParser()
parser.add_argument("--porta", type=int, default=8123)
parser.add_argument("--cors", default="*")
parser.add_argument("--pasta-pdf", default="/tmp/c317-rel-e2e")
args = parser.parse_args()

from pydantic import SecretStr  # noqa: E402
from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from config import settings  # noqa: E402

settings.jwt_secret = SecretStr(token_urlsafe(48))
settings.cors_origins = [args.cors]

from database import get_db  # noqa: E402
from models.relatorio import Auditoria, RelatorioAdministrativo  # noqa: E402
from models.login_limits import LoginLimit  # noqa: E402
from models.usuario import Usuario  # noqa: E402
from models.upload import Upload  # noqa: E402
from models.execucao_pipeline import ExecucaoPipeline  # noqa: E402
from services import github_actions  # noqa: E402
from services import auth, storage  # noqa: E402

engine = create_engine(
    "sqlite+pysqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
with engine.begin() as db:
    db.exec_driver_sql("ATTACH DATABASE ':memory:' AS app")
for modelo in (Usuario, RelatorioAdministrativo, Auditoria, LoginLimit, Upload, ExecucaoPipeline):
    modelo.__table__.create(engine)

SENHA = "senha-do-e2e-local"
USUARIO = "editor.e2e@example.org"
with Session(engine) as db:
    db.add(
        Usuario(
            nome="Editor E2E",
            email=USUARIO,
            senha_hash=auth._senhas.hash(SENHA),
            papel="editor",
            ativo=True,
        )
    )
    db.commit()


def get_test_db():
    with Session(engine) as db:
        yield db


# Storage local: só registra as gravações, sem HTTP e sem bucket real.
gravados: list[str] = []
storage.gravar_pdf = lambda caminho, conteudo: gravados.append(caminho)  # noqa: E731
storage.remover_pdf = lambda caminho: gravados.remove(caminho)  # noqa: E731

storage.gravar_csv = lambda caminho, conteudo: gravados.append(caminho)
# remover_objeto é um alias fixado na importação; trocar remover_pdf não o alcança.
storage.remover_objeto = lambda caminho: gravados.remove(caminho)
# Exercita o fallback real da API, sem disparar GitHub Actions.
def indisponivel(upload_id):
    raise github_actions.DispatchError("Disparo indisponível no sandbox")
github_actions.disparar = indisponivel

from main import app  # noqa: E402
from fastapi import Body  # noqa: E402

app.dependency_overrides[get_db] = get_test_db


@app.post("/_teste/usuario")
def mudar_usuario(dados: Annotated[dict, Body()]):
    """Altera papel/ativo do usuário: papel inválido → 403, inativo → 401 reais."""
    with Session(engine) as db:
        usuario = db.scalar(select(Usuario).where(Usuario.email == dados["email"]))
        if "papel" in dados:
            usuario.papel = dados["papel"]
        if "ativo" in dados:
            usuario.ativo = bool(dados["ativo"])
        db.commit()
        return {"papel": usuario.papel, "ativo": usuario.ativo}


@app.post("/_teste/limite")
def mudar_limite(dados: Annotated[dict, Body()]):
    """Ajusta o limite de PDF em tempo de execução para provocar um 413 real."""
    settings.relatorio_max_bytes = int(dados["bytes"])
    return {"relatorio_max_bytes": settings.relatorio_max_bytes}


@app.get("/_teste/gravados")
def listar_gravados():
    return {"gravados": gravados}


@app.get("/_teste/identidade")
def identidade():
    """Marca este processo como o sandbox do E2E, nunca a API de verdade."""
    return {"identidade": "c317-relatorios-e2e"}


if __name__ == "__main__":
    pasta = Path(args.pasta_pdf)
    pasta.mkdir(parents=True, exist_ok=True)
    from pypdf import PdfWriter

    valido = pasta / "valido.pdf"
    escritor = PdfWriter()
    escritor.add_blank_page(width=72, height=72)
    with valido.open("wb") as arq:
        escritor.write(arq)
    (pasta / "conteudo-ruim.pdf").write_bytes(b"isto nao e um PDF de verdade")
    (pasta / "vazio.pdf").write_bytes(b"")

    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=args.porta, log_level="warning")
