"""Callback do Actions para app.execucao_pipeline, usando o DATABASE_URL do publisher.

O sucesso é confirmado pelo publisher na transação de serving, nunca por este CLI.
"""

import argparse
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

TIPOS = ("hospedagem", "emprego", "empresas", "fluxo")


@dataclass
class Linhas:
    aceitas: int = 0
    rejeitadas: int = 0
    uploads: dict[int, tuple[int, int]] = field(default_factory=dict)


def contar_linhas(caminho: Path) -> Linhas:
    """Conta a validação antes da deduplicação; não confunde linhas brutas com séries gold."""
    import duckdb

    resultado = Linhas()
    with duckdb.connect(str(caminho), read_only=True) as db:
        for tipo in TIPOS:
            linhas = db.execute(f"""
                SELECT _upload_id,
                       count(*) FILTER (WHERE _motivo IS NULL),
                       count(*) FILTER (WHERE _motivo IS NOT NULL)
                FROM silver.val_{tipo} GROUP BY _upload_id
            """).fetchall()
            for upload_id, aceitas, rejeitadas in linhas:
                resultado.aceitas += aceitas
                resultado.rejeitadas += rejeitadas
                if upload_id is not None:
                    anterior = resultado.uploads.get(upload_id, (0, 0))
                    resultado.uploads[upload_id] = (
                        anterior[0] + aceitas, anterior[1] + rejeitadas,
                    )
    return resultado


def iniciar(dsn: str, run_id: str, tentativa: int, upload_id: int | None,
            log_url: str) -> int | None:
    with psycopg.connect(dsn, sslmode="require", connect_timeout=20) as db:
        # Serializa a vinculação de um registro enfileirado e os retries do callback inicial.
        db.execute("SELECT pg_advisory_xact_lock(31733)")
        existente = db.execute("""
            SELECT id, upload_id, status FROM app.execucao_pipeline
            WHERE run_id_gh = %s AND run_attempt = %s
        """, (run_id, tentativa)).fetchone()
        if existente:
            if existente[1] != upload_id:
                raise RuntimeError("Execução já vinculada a outro upload")
            if existente[2] == "enfileirado":
                db.execute("""
                    UPDATE app.execucao_pipeline
                    SET status = 'executando', log_url = %s, iniciado_em = now(),
                        log_resumo = 'Pipeline iniciado'
                    WHERE id = %s AND status = 'enfileirado'
                """, (log_url, existente[0]))
            return existente[0]
        if upload_id is not None:
            upload = db.execute(
                "SELECT status FROM app.upload WHERE id = %s FOR UPDATE", (upload_id,)
            ).fetchone()
            if not upload or upload[0] not in ("em_revisao", "publicado"):
                raise RuntimeError("Upload inexistente ou não aprovado para processamento")
            enfileirada = db.execute("""
                SELECT id FROM app.execucao_pipeline
                WHERE upload_id = %s AND status = 'enfileirado' AND run_id_gh IS NULL
                ORDER BY id LIMIT 1 FOR UPDATE
            """, (upload_id,)).fetchone()
            if enfileirada:
                db.execute("""
                    UPDATE app.execucao_pipeline
                    SET status = 'executando', run_id_gh = %s, run_attempt = %s,
                        log_url = %s, iniciado_em = now(), log_resumo = 'Pipeline iniciado'
                    WHERE id = %s
                """, (run_id, tentativa, log_url, enfileirada[0]))
                return enfileirada[0]
            if upload[0] == "publicado":
                # O pedido já foi atendido por outro run (ex.: cron concorrente fechou
                # a solicitação enfileirada). Sem execução nova nem republicação.
                return None
        return db.execute("""
            INSERT INTO app.execucao_pipeline
                (upload_id, run_id_gh, run_attempt, status, log_url, log_resumo)
            VALUES (%s, %s, %s, 'executando', %s, 'Pipeline iniciado') RETURNING id
        """, (upload_id, run_id, tentativa, log_url)).fetchone()[0]


def bloquear_execucao(cur, execucao_id: int, linhas: Linhas) -> int | None:
    cur.execute("""SELECT upload_id, status FROM app.execucao_pipeline
        WHERE id = %s FOR UPDATE""", (execucao_id,))
    execucao = cur.fetchone()
    if not execucao or execucao[1] != "executando":
        raise RuntimeError("Execução não está em processamento")
    upload_id = execucao[0]
    if upload_id is not None:
        if linhas.uploads.get(upload_id, (0, 0))[0] == 0:
            raise RuntimeError("Upload sem linhas aceitas nesta execução; nada foi publicado")
        cur.execute("SELECT status FROM app.upload WHERE id = %s FOR UPDATE", (upload_id,))
        if cur.fetchone()[0] not in ("em_revisao", "publicado"):
            raise RuntimeError("Upload não está aprovado para publicação")
    return upload_id


def concluir(cur, execucao_id: int, upload_id: int | None,
             contribuintes: set[int], versao: str,
             linhas: Linhas, sem_mudanca: bool) -> None:
    if upload_id is not None and upload_id not in contribuintes:
        # O pedido explícito não virou indicador (100% rejeitado ou fora do setor):
        # a execução falha para o gestor, mas serving já atualizado segue publicado.
        cur.execute("""
            UPDATE app.execucao_pipeline SET status = 'falha', finalizado_em = now(),
                linhas_aceitas = %s, linhas_rejeitadas = %s, log_resumo = %s WHERE id = %s
        """, (linhas.aceitas, linhas.rejeitadas,
              "Upload não contribuiu para os indicadores; permanece em revisão", execucao_id))
        if upload_id in linhas.uploads:
            aceitas, rejeitadas = linhas.uploads[upload_id]
            cur.execute("""
                UPDATE app.upload SET linhas_aceitas = %s, linhas_rejeitadas = %s
                WHERE id = %s AND status = 'em_revisao'
            """, (aceitas, rejeitadas, upload_id))
        return
    resumo = "Sem alterações; mantida a versão publicada" if sem_mudanca else "Publicação concluída"
    cur.execute("""
        UPDATE app.execucao_pipeline SET status = 'sucesso', finalizado_em = now(),
            versao_publicada = %s, linhas_aceitas = %s, linhas_rejeitadas = %s,
            log_resumo = %s WHERE id = %s
    """, (versao, linhas.aceitas, linhas.rejeitadas, resumo, execucao_id))
    # Cron e disparo manual não trazem upload_id: aplica-se a todo upload em revisão
    # presente na landing. Contagens são sempre gravadas; só quem contribuiu para os
    # indicadores vira publicado — o resto fica em_revisao com a contagem para correção.
    pendentes = {upload_id} if upload_id is not None else set(linhas.uploads)
    for pendente in sorted(p for p in pendentes if p is not None):
        aceitas, rejeitadas = linhas.uploads.get(pendente, (0, 0))
        autor = None
        if aceitas > 0 and pendente in contribuintes:
            cur.execute("""
                UPDATE app.upload SET status = 'publicado', linhas_aceitas = %s,
                    linhas_rejeitadas = %s WHERE id = %s AND status = 'em_revisao'
                RETURNING usuario_id
            """, (aceitas, rejeitadas, pendente))
            autor = cur.fetchone()
            if autor:
                # O pedido enfileirado pelo UC10 foi atendido por esta execução:
                # fecha a solicitação original para ela não ficar pendente para sempre.
                cur.execute("""
                    UPDATE app.execucao_pipeline SET status = 'sucesso',
                        finalizado_em = now(), versao_publicada = %s, log_resumo = %s
                    WHERE upload_id = %s AND status = 'enfileirado' AND id <> %s
                """, (versao, f"Publicado pela execução {execucao_id}",
                      pendente, execucao_id))
        else:
            cur.execute("""
                UPDATE app.upload SET linhas_aceitas = %s, linhas_rejeitadas = %s
                WHERE id = %s AND status = 'em_revisao'
            """, (aceitas, rejeitadas, pendente))
        # Já publicado ou rejeitado não gera auditoria nova — o RETURNING veio vazio.
        if autor:
            cur.execute("""
                INSERT INTO app.auditoria (usuario_id, acao, entidade, entidade_id, detalhe)
                VALUES (%s, 'publicou', 'upload', %s, %s)
            """, (autor[0], str(pendente), Jsonb({"versao": versao, "execucao_id": execucao_id})))
    if upload_id is None:
        # Solicitações enfileiradas antes deste run já passaram pela landing montada
        # acima: quem contribuiu foi fechada como sucesso no laço; as demais (upload
        # rejeitado, retirado ou fora da landing) nunca seriam conciliadas e ficariam
        # pendentes para sempre, bloqueando retiradas e novas solicitações.
        cur.execute("""
            UPDATE app.execucao_pipeline SET status = 'falha', finalizado_em = now(),
                log_resumo = %s
            WHERE status = 'enfileirado' AND id < %s
        """, (f"Sem contribuição para os indicadores na execução {execucao_id}",
              execucao_id))


def falhar(dsn: str, execucao_id: int, resumo: str, linhas: Linhas | None = None) -> None:
    with psycopg.connect(dsn, sslmode="require", connect_timeout=20) as db:
        execucao = db.execute("""SELECT upload_id, status FROM app.execucao_pipeline
            WHERE id = %s FOR UPDATE""", (execucao_id,)).fetchone()
        if not execucao:
            raise RuntimeError("Execução inexistente")
        # Um erro de artefato ou retry tardio nunca rebaixa uma publicação já confirmada.
        if execucao[1] != "executando":
            return
        contagem = linhas or Linhas()
        db.execute("""
            UPDATE app.execucao_pipeline SET status = 'falha', finalizado_em = now(),
                log_resumo = %s, linhas_aceitas = %s, linhas_rejeitadas = %s WHERE id = %s
        """, (resumo[:2000], contagem.aceitas, contagem.rejeitadas, execucao_id))
        if execucao[0] in contagem.uploads:
            aceitas, rejeitadas = contagem.uploads[execucao[0]]
            db.execute("""UPDATE app.upload SET linhas_aceitas = %s, linhas_rejeitadas = %s
                WHERE id = %s AND status = 'em_revisao'""", (aceitas, rejeitadas, execucao[0]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("acao", choices=("iniciar", "finalizar"))
    args = parser.parse_args()
    dsn = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    if args.acao == "iniciar":
        run_id = os.environ["GITHUB_RUN_ID"]
        tentativa = int(os.environ["GITHUB_RUN_ATTEMPT"])
        if not run_id.isdecimal() or tentativa < 1:
            raise RuntimeError("Identificação inválida do run")
        upload_id = int(os.environ["UPLOAD_ID"]) if os.environ.get("UPLOAD_ID") else None
        url = (f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}"
               f"/actions/runs/{run_id}/attempts/{tentativa}")
        execucao_id = iniciar(dsn, run_id, tentativa, upload_id, url)
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as arquivo:
            # id vazio + skip=true sinaliza "já atendido por outro run": o workflow
            # encerra aqui, sem landing, dbt ou publicação fora de execução registrada.
            arquivo.write(f"id={execucao_id or ''}\n")
            arquivo.write(f"skip={'true' if execucao_id is None else 'false'}\n")
    else:
        caminho = Path("data/target/observatorio.duckdb")
        linhas = None
        if caminho.exists():
            try:
                linhas = contar_linhas(caminho)
            except Exception:
                print("Contagem indisponível: validação silver incompleta", file=sys.stderr)
            try:
                from publicar import exportar_quarentena
                exportar_quarentena(caminho, Path("data/target/quarentena.csv"))
            except Exception:
                print("Quarentena indisponível nesta execução", file=sys.stderr)
        if os.environ.get("DBT_OUTCOME") == "failure":
            resumo = "Falha nos modelos/testes de qualidade do dbt; serving preservado"
        elif os.environ.get("PUBLISH_OUTCOME") == "failure":
            resumo = "Falha na materialização; transação revertida e serving preservado"
        else:
            resumo = "Pipeline interrompido antes de confirmar a publicação; serving preservado"
        if linhas is None:
            resumo += "; contagem de linhas indisponível"
        falhar(dsn, int(os.environ["EXECUCAO_ID"]), resumo, linhas)


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:
        # Nunca devolver DSN, credenciais ou conteúdo de uploads nos logs públicos do Actions.
        print(f"Falha ao registrar execução: {type(erro).__name__}", file=sys.stderr)
        sys.exit(1)
