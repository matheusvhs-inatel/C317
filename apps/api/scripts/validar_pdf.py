"""Worker descartável: não imprime conteúdo nem detalhes do parser de PDF."""

import resource
import sys

# Limites são aplicados antes de importar o parser (Linux de produção e macOS de teste).
resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
# RLIMIT_AS é suportado no Linux; no macOS a disponibilidade de endereço é diferente.
if sys.platform == "linux":
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
from pypdf import PdfReader  # noqa: E402

try:
    reader = PdfReader(sys.argv[1], strict=True)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 2000:
        sys.exit(1)
except Exception:
    sys.exit(1)
