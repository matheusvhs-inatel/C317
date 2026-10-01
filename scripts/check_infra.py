"""Valida secrets no runner; nunca imprime URLs, chaves ou erros do cliente."""
import json
import base64
import os
import sys
import uuid
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

import psycopg


def request(url, method="GET", data=None, headers=None):
    try:
        with urlopen(Request(url, data=data, headers=headers or {}, method=method), timeout=30) as response:
            return response.status, response.read()
    except HTTPError as error:
        return error.code, b""


def main():
    required = ("DATABASE_URL", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_STORAGE_BUCKET", "STORAGE_LANDING_PREFIX")
    for key in required:
        if not os.environ.get(key):
            raise RuntimeError(f"Variável ausente: {key}")
    database_url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1).replace("postgresql+asyncpg://", "postgresql://", 1)
    with psycopg.connect(database_url, connect_timeout=20, sslmode="require") as connection:
        # O pooler termina TLS; pg_stat_ssl mostra a conexão interna dele.
        assert connection.pgconn.ssl_in_use, "Conexão sem SSL"
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            assert cursor.fetchone() == (1,), "Consulta PostgreSQL falhou"
    print("PASS: DATABASE_URL conecta ao PostgreSQL com SSL e executa SELECT 1")
    base = os.environ["SUPABASE_URL"].rstrip("/")
    parsed = urlsplit(base)
    assert parsed.scheme == "https", "Storage exige HTTPS"
    host = parsed.hostname or ""
    assert host.endswith(".supabase.co") and host.count(".") == 2 and host.split(".")[0], "SUPABASE_URL não é a URL raiz de um projeto Supabase"
    assert not (parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password or parsed.port), "SUPABASE_URL deve conter apenas a URL raiz do projeto"
    project_ref = host.split(".")[0]
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    assert key == key.strip(), "Chave do Storage contém espaços ou quebra de linha nas extremidades"
    if key.count(".") == 2:
        claims = json.loads(base64.urlsafe_b64decode(key.split(".")[1] + "=="))
        assert claims.get("role") == "service_role", "Secret do Storage não contém uma chave service_role"
        assert claims.get("ref") == project_ref, "Chave do Storage pertence a outro projeto"
    print("PASS: URL e identificação da credencial correspondem ao projeto C317")
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    bucket = quote(os.environ["SUPABASE_STORAGE_BUCKET"], safe="")
    status, body = request(f"{base}/storage/v1/bucket/{bucket}", headers=headers)
    assert status == 200, f"Consulta do bucket falhou (HTTP {status})"
    assert json.loads(body)["public"] is False, "Bucket precisa ser privado"
    path = os.environ["STORAGE_LANDING_PREFIX"].strip("/") + "/infra-check-" + uuid.uuid4().hex + ".txt"
    object_url = f"{base}/storage/v1/object/{bucket}/{quote(path, safe='/')}"
    payload = b"C317: teste descartavel de infraestrutura\n"
    uploaded = False
    try:
        status, _ = request(object_url, "POST", payload, {**headers, "Content-Type": "text/plain", "x-upsert": "false"})
        assert status in (200, 201), f"Upload falhou (HTTP {status})"
        uploaded = True
        status, body = request(object_url, headers=headers)
        assert status == 200 and body == payload, "Leitura do objeto falhou"
        public_url = f"{base}/storage/v1/object/public/{bucket}/{quote(path, safe='/')}"
        for url in (object_url, public_url):
            status, _ = request(url)
            assert status in (400, 401, 403, 404), "Objeto acessível sem autenticação"
        print("PASS: bucket privado; upload e leitura autenticados; acesso anônimo negado")
    finally:
        original_error = sys.exc_info()[0] is not None
        if uploaded:
            try:
                status, _ = request(f"{base}/storage/v1/object/{bucket}", "DELETE", json.dumps({"prefixes": [path]}).encode(), {**headers, "Content-Type": "application/json"})
                assert status == 200, "Limpeza do objeto de teste falhou"
            except Exception:
                if not original_error:
                    raise RuntimeError("Limpeza do objeto de teste falhou") from None
                print("WARN: limpeza do objeto de teste falhou; erro original preservado", file=sys.stderr)
            else:
                print("PASS: objeto descartável removido")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Erros de bibliotecas podem incluir a URL e outros dados de conexão.
        message = str(error) if isinstance(error, (AssertionError, RuntimeError)) else type(error).__name__
        print(f"FAIL: {message}", file=sys.stderr)
        sys.exit(1)
