"""dbt real e PostgreSQL descartável para os testes de qualidade e rollback (#41)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"


def project_at(path):
    database = path / "target" / "observatorio.duckdb"

    def run(*arguments):
        result = subprocess.run(
            [str(Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")),
             *arguments, "--project-dir", str(path), "--profiles-dir", str(path)],
            cwd=path,
            env={**os.environ, "DBT_DUCKDB_PATH": database.as_posix(),
                 "DBT_SEND_ANONYMOUS_USAGE_STATS": "false", "DBT_PARTIAL_PARSE": "false"},
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
        )
        return result

    return SimpleNamespace(path=path, database=database, run=run)


@pytest.fixture(scope="session")
def built_project(tmp_path_factory):
    path = tmp_path_factory.mktemp("dbt-fixtures")
    for directory in ("models", "macros", "tests", "seeds"):
        shutil.copytree(DATA / directory, path / directory)
    for filename in ("dbt_project.yml", "profiles.yml"):
        shutil.copyfile(DATA / filename, path / filename)
    shutil.copytree(DATA / "fixtures" / "landing", path / "landing")
    project = project_at(path)
    result = project.run("build")
    assert result.returncode == 0, result.stdout + result.stderr
    return project


@pytest.fixture
def dbt_project(built_project, tmp_path):
    # Cada cenário altera apenas a própria cópia, inclusive modelos e artefatos.
    path = tmp_path / "project"
    shutil.copytree(built_project.path, path)
    return project_at(path)


@pytest.fixture
def pipeline_database():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Requer o PostgreSQL TLS local de scripts/relatorios/compose.yml")
    url = urlsplit(dsn)
    if (url.scheme != "postgresql" or url.hostname not in ("127.0.0.1", "localhost")
            or url.port != 15435 or url.path != "/c317_relatorios_test"):
        pytest.fail("TEST_DATABASE_URL deve apontar somente ao banco local descartável")
    name = "c317_pipeline_test_" + uuid4().hex
    test_dsn = url._replace(path="/" + name).geturl()
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
        try:
            result = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT / "apps" / "api",
                env={**os.environ, "DATABASE_URL": test_dsn, "JWT_SECRET": ""},
                capture_output=True, text=True, timeout=60,
            )
            assert result.returncode == 0, result.stderr
            with psycopg.connect(test_dsn) as db:
                db.execute("""TRUNCATE app.auditoria, app.relatorio, app.upload,
                    app.execucao_pipeline, app.usuario, serving.relatorio, serving.serie,
                    serving.resumo_card, serving.indicador, serving.versao
                    RESTART IDENTITY CASCADE""")
                db.execute("""INSERT INTO app.usuario (id, nome, email, senha_hash)
                    VALUES (1, 'Gestor fictício', 'gestor@example.org', 'hash-de-teste')""")
                db.execute("""INSERT INTO app.upload
                    (id, usuario_id, nome_arquivo, caminho_landing, hash_sha256, tipo_dado, status)
                    VALUES (42, 1, 'exemplo_upload.csv', 'landing/hospedagem/42__exemplo_upload.csv',
                            'hash-ficticio-41', 'hospedagem', 'em_revisao')""")
                db.execute("""INSERT INTO app.relatorio
                    (numero, ano, titulo, url_pdf, publicado_por)
                    VALUES (1, 2026, 'Relatório anterior', 'relatorios/ficticio.pdf', 1)""")
            yield test_dsn
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
