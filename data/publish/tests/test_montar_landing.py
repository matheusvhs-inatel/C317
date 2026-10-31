"""Download da landing com um Storage falso que pagina como o do Supabase (limit/offset)."""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import montar_landing  # noqa: E402


def storage_falso(arquivos: dict[str, bytes]):
    """Sobe um Storage que lista em páginas e serve os objetos; devolve (url, servidor)."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            pasta = corpo["prefix"].rstrip("/") + "/"
            nomes = sorted(c[len(pasta):] for c in arquivos if c.startswith(pasta))
            pagina = nomes[corpo["offset"]:corpo["offset"] + corpo["limit"]]
            itens = [{"name": n, "id": n} for n in pagina]
            if corpo["offset"] == 0 and nomes:
                itens.insert(0, {"name": "subpasta", "id": None})  # subpastas vêm sem id
            self._responder(json.dumps(itens).encode())

        def do_GET(self):
            caminho = self.path.split("/storage/v1/object/c317/", 1)[1]
            self._responder(arquivos[caminho])

        def _responder(self, dados: bytes):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(dados)

        def log_message(self, *args):
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{servidor.server_port}", servidor


@pytest.mark.parametrize("quantidade", [1, 1000, 1001, 2500])
def test_baixa_todas_as_paginas(tmp_path, monkeypatch, quantidade):
    monkeypatch.setattr(montar_landing, "ler_retirados", lambda: set())
    arquivos = {f"landing/hospedagem/{i:05d}__planilha.csv": b"periodo\n2025-01\n" for i in range(quantidade)}
    url, servidor = storage_falso(arquivos)
    monkeypatch.setenv("SUPABASE_URL", url)
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "chave-de-teste")
    monkeypatch.setenv("SUPABASE_STORAGE_BUCKET", "c317")
    monkeypatch.setenv("STORAGE_LANDING_PREFIX", "landing/")
    try:
        baixados = montar_landing.baixar_uploads(tmp_path)
    finally:
        servidor.shutdown()

    assert baixados == quantidade
    assert len(list((tmp_path / "hospedagem").glob("*.csv"))) == quantidade


def test_sem_storage_configurado_usa_so_os_simulados(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    assert montar_landing.baixar_uploads(tmp_path) == 0


def test_nao_baixa_planilha_retirada(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://storage.example")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "teste")
    monkeypatch.setattr(montar_landing, "ler_retirados", lambda: {"12"})
    monkeypatch.setattr(montar_landing, "_listar", lambda *args: [
        {"id": "obj", "name": "12__planilha.csv"}
    ])
    monkeypatch.setattr(montar_landing, "_storage", lambda *args: pytest.fail("Baixou arquivo retirado"))
    assert montar_landing.baixar_uploads(tmp_path) == 0
