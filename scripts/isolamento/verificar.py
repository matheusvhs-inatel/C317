"""Demonstração da #44 com Postgres TLS, dbt, publisher, API e portal reais e locais."""

import copy
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
OUT = Path("/evidencias")
OUT.mkdir(parents=True, exist_ok=True)
API = os.environ["API_URL"]
PORTAL = os.environ["PORTAL_URL"]
LOG = []


def registrar(mensagem):
    print(mensagem, flush=True)
    LOG.append(mensagem)


def executar(args, cwd=ROOT, sucesso=True):
    resultado = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=180)
    LOG.append(resultado.stdout + resultado.stderr)
    if (resultado.returncode == 0) != sucesso:
        raise AssertionError(f"Resultado inesperado de {args[0]}: {resultado.returncode}")
    return resultado


def obter(url):
    with urlopen(url, timeout=10) as resposta:
        assert resposta.status == 200
        return resposta.read()


def estado():
    caminhos = ["/health", "/api/v1/indicadores", "/api/v1/series?indicador=visitantes",
                "/api/v1/dashboard/resumo", "/api/v1/relatorios", "/api/v1/meta/atualizacao"]
    respostas = {c: json.loads(obter(API + c)) for c in caminhos}
    assert respostas["/api/v1/series?indicador=visitantes"]
    assert b"Indicadores gerais" in obter(PORTAL)
    assert b"S\xc3\xa9ries" in obter(PORTAL + "/series")
    return respostas


def main():
    # O serviço é exclusivo desta composição: impede apontar este teste ao banco da equipe.
    assert "@banco:5432/isolamento" in os.environ["DATABASE_URL"]
    for _ in range(60):
        try:
            obter(API + "/health")
            obter(PORTAL)
            break
        except Exception:
            time.sleep(1)
    else:
        raise AssertionError("API/portal não iniciaram")

    executar([sys.executable, "-m", "alembic", "upgrade", "head"], ROOT / "apps/api")
    executar(["dbt", "build", "--vars", '{"landing_path":"fixtures/landing"}'], ROOT / "data")
    executar([sys.executable, "data/publish/publicar.py", "--duckdb", "data/target/observatorio.duckdb"])
    antes = estado()
    # Os cenários posteriores do publisher usam o gold concluído, mesmo se uma interrupção
    # deixar a nova tentativa de processamento sem banco analítico legível.
    gold_concluido = Path("/tmp/gold-concluido.duckdb")
    shutil.copyfile(ROOT / "data/target/observatorio.duckdb", gold_concluido)
    registrar("PASS: publicação real de fixtures; API e portal respondem HTTP 200")

    # Uma falha real de modelo impede a etapa de publicação, como no workflow.
    modelo = ROOT / "data/models/gold/falha_isolamento.sql"
    modelo.write_text("select * from tabela_inexistente_para_teste_de_isolamento\n")
    try:
        executar(["dbt", "build", "--select", "falha_isolamento"], ROOT / "data", sucesso=False)
    finally:
        modelo.unlink()
    assert estado() == antes
    registrar("PASS: dbt falhou; publisher não executado; portal e todas as consultas mantêm a publicação")

    # Interrompe um processo analítico real. A API e o portal são outros serviços.
    with (OUT / "processo-interrompido.log").open("w") as log:
        processo = subprocess.Popen(["dbt", "build", "--vars", '{"landing_path":"fixtures/landing"}'], cwd=ROOT / "data", stdout=log, stderr=log)
        try:
            limite = time.monotonic() + 60
            while "OK created" not in (OUT / "processo-interrompido.log").read_text():
                if processo.poll() is not None or time.monotonic() > limite:
                    raise AssertionError("Nenhum modelo concluído antes da interrupção")
                time.sleep(.02)
            assert processo.poll() is None, "Processo já encerrou antes da interrupção"
            processo.terminate()
            codigo = processo.wait(timeout=10)
        except subprocess.TimeoutExpired:
            processo.kill()
            codigo = processo.wait(timeout=10)
        finally:
            if processo.poll() is None:
                processo.kill()
                processo.wait(timeout=10)
        assert codigo != 0
    assert estado() == antes
    registrar("PASS: dbt interrompido após concluir um modelo; versão, valores, fontes e atualização preservados")
    interrupcao = OUT / "processo-interrompido.log"
    interrupcao.write_text("\n".join(linha.rstrip() for linha in interrupcao.read_text().splitlines()) + "\n")

    # Também cobre falha depois de o publisher apagar o conteúdo dentro da transação.
    spec = importlib.util.spec_from_file_location("publisher_isolamento", ROOT / "data/publish/publicar.py")
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)
    dados, versao = publisher.ler_gold(gold_concluido)
    invalidos = copy.deepcopy(dados)
    colunas, linhas = invalidos["serie"]
    primeira = list(linhas[0])
    primeira[colunas.index("indicador_id")] = "indicador_inexistente"
    invalidos["serie"] = (colunas, [tuple(primeira)] + linhas[1:])
    import psycopg
    try:
        publisher.publicar(os.environ["DATABASE_URL"], invalidos, ("falha-teste", datetime.now(timezone.utc), versao[2], "checksum-falha"), True)
    except psycopg.errors.ForeignKeyViolation:
        pass
    else:
        raise AssertionError("Publicação inválida deveria falhar")
    depois = estado()
    assert depois == antes
    registrar("PASS: COPY inválido gerou rollback; nenhuma mudança parcial em serving")
    assert publisher.publicar(os.environ["DATABASE_URL"], dados, versao, False) is False
    assert estado() == antes
    registrar("PASS: reexecução com checksum igual não republica")

    resultado = {"data_utc": datetime.now(timezone.utc).isoformat(), "ambiente": "Docker local descartável; sem Supabase ou secrets", "cenarios": [x for x in LOG if x.startswith("PASS:")], "antes": antes, "depois": depois, "hash_respostas": hashlib.sha256(json.dumps(antes, sort_keys=True).encode()).hexdigest(), "status": "PASS"}
    (OUT / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    try:
        main()
    finally:
        (OUT / "execucao.log").write_text("\n".join(linha.rstrip() for linha in "\n".join(LOG).splitlines()) + "\n")
