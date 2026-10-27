"""Cria uma conta individual, solicitando a senha sem ecoá-la no terminal.

Uso, a partir de apps/api:
    python scripts/criar_usuario.py --nome "Gestor" --email gestor@example.org --papel admin
"""

import argparse
import getpass
import sys
from pathlib import Path

RAIZ_API = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_API))

from pydantic import ValidationError  # noqa: E402
from sqlalchemy.exc import SQLAlchemyError  # noqa: E402

from database import SessionLocal  # noqa: E402
from schemas.auth import UsuarioNovo  # noqa: E402
from services.auth import criar_usuario  # noqa: E402

CAMPOS_USUARIO = ("nome", "email", "senha", "papel")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--nome", required=True, help="nome da pessoa")
    parser.add_argument("--email", required=True, help="e-mail de acesso")
    parser.add_argument("--papel", choices=("admin", "editor"), default="editor")
    args = parser.parse_args()

    try:
        senha = getpass.getpass("Senha (mínimo de 12 caracteres): ")
        confirmacao = getpass.getpass("Confirme a senha: ")
        if senha != confirmacao:
            print("As senhas não conferem.", file=sys.stderr)
            return 2
        dados = UsuarioNovo(
            nome=args.nome, email=args.email, senha=senha, papel=args.papel
        )
        with SessionLocal() as db:
            criar_usuario(db, dados)
    except ValidationError as erro:
        # Exibe regras e campos conhecidos, nunca o conteúdo da entrada.
        detalhes = erro.errors(
            include_input=False, include_context=False, include_url=False
        )
        campos = {
            item["loc"][0]
            for item in detalhes
            if item.get("loc") and item["loc"][0] in CAMPOS_USUARIO
        }
        por_campo = {
            "nome": "Nome inválido: informe de 1 a 200 caracteres.",
            "email": "E-mail inválido: informe um endereço válido com até 254 caracteres.",
            "senha": (
                "Senha inválida: use de 12 a 1024 caracteres "
                f"(recebidos: {len(senha)})."
            ),
            "papel": "Papel inválido: use admin ou editor.",
        }
        mensagens = [por_campo[campo] for campo in CAMPOS_USUARIO if campo in campos]
        if not mensagens:
            mensagens = ["Dados inválidos. Confira nome, e-mail, senha e papel."]
        for mensagem in mensagens:
            print(mensagem, file=sys.stderr)
        return 2
    except ValueError as erro:
        print(str(erro), file=sys.stderr)
        return 2
    except SQLAlchemyError:
        # O driver pode incluir credenciais de conexão; não imprimir a exceção.
        print(
            "Não foi possível acessar o banco. Confira DATABASE_URL e as migrações.",
            file=sys.stderr,
        )
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nCriação cancelada.", file=sys.stderr)
        return 130

    print("Usuário criado com sucesso.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
