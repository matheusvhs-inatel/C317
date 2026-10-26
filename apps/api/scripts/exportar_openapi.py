"""Grava o contrato OpenAPI da API em `apps/api/openapi.json`.

O arquivo versionado é a fonte da verdade entre front e back: o front gera seus tipos a partir
dele (`npm run api:tipos` em apps/web), e o CI roda este script com `--verificar` para barrar PR
que muda a API sem atualizar o contrato.

Uso, a partir de apps/api:
    .venv/bin/python scripts/exportar_openapi.py              # regrava openapi.json
    .venv/bin/python scripts/exportar_openapi.py --verificar  # só confere, sai com 1 se divergir
"""
import argparse
import json
import sys
from pathlib import Path

RAIZ_API = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ_API))

from main import app  # noqa: E402  (precisa do sys.path acima)

DESTINO = RAIZ_API / "openapi.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verificar", action="store_true", help="não grava; falha se o arquivo estiver desatualizado")
    args = parser.parse_args()

    esquema = app.openapi()
    if args.verificar:
        # Compara o conteúdo, não o texto: diferença só de formatação não é mudança de contrato.
        if not DESTINO.exists() or json.loads(DESTINO.read_text(encoding="utf-8")) != esquema:
            print(
                "apps/api/openapi.json está desatualizado. Rode, em apps/api:\n"
                "  .venv/bin/python scripts/exportar_openapi.py\n"
                "e depois, em apps/web: npm run api:tipos",
                file=sys.stderr,
            )
            return 1
        print("Contrato OpenAPI em dia.")
        return 0

    DESTINO.write_text(json.dumps(esquema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Contrato gravado em {DESTINO.relative_to(RAIZ_API.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
