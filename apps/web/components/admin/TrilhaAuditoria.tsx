"use client";

import { PublicarAgora } from "@/components/admin/PublicarAgora";
import { useEffect, useState } from "react";
import { Carregando, Erro, Vazio } from "@/components/dashboard/Estados";
import type { AuditoriaApi, EntidadeAuditada, EventoAuditoria, PaginaAuditoria } from "@/lib/admin/auditoria";

const POR_PAGINA = 25;

const FILTROS: { valor: EntidadeAuditada | ""; rotulo: string }[] = [
  { valor: "", rotulo: "Todos os eventos" },
  { valor: "upload", rotulo: "Planilhas" },
  { valor: "relatorio", rotulo: "Relatórios" },
  { valor: "versao", rotulo: "Publicações de dados" },
];

const ACOES: Record<string, string> = {
  retirou: "Solicitou retirada",
  recebeu: "Recebeu",
  solicitou_publicacao: "Solicitou publicação",
  publicou: "Publicou",
  atualizou_procedencia: "Atualizou procedência",
};

const ENTIDADES: Record<string, string> = { upload: "Planilha", relatorio: "Relatório", versao: "Versão" };

const dataHora = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Sao_Paulo",
});

/** Detalhe em texto curto. Genérico de propósito: ações novas aparecem sem mudar a tela. */
function resumirDetalhe(detalhe: EventoAuditoria["detalhe"]) {
  return Object.entries(detalhe)
    .map(([chave, valor]) => {
      const texto = Array.isArray(valor) ? valor.join(", ") || "nenhum" : String(valor);
      // Hashes completos não ajudam na leitura; os 12 primeiros caracteres identificam o arquivo.
      const curto = /^[0-9a-f]{32,}$/.test(texto) ? `${texto.slice(0, 12)}…` : texto;
      return `${chave.replace(/_/g, " ")}: ${curto}`;
    })
    .join(" · ");
}

/** Trilha de auditoria do painel (UC13): quem publicou o quê e quando. */
export function TrilhaAuditoria({ api }: { api: AuditoriaApi }) {
  const [entidade, setEntidade] = useState<EntidadeAuditada | "">("");
  const [deslocamento, setDeslocamento] = useState(0);
  const [estado, setEstado] = useState<
    { status: "carregando" } | { status: "erro"; mensagem: string } | { status: "ok"; pagina: PaginaAuditoria }
  >({ status: "carregando" });

  const [removendo, setRemovendo] = useState(false);
  const [aviso, setAviso] = useState("");
  const [erroAcao, setErroAcao] = useState("");
  async function retirar(evento: EventoAuditoria) {
    if (removendo || (evento.entidade !== "upload" && evento.entidade !== "relatorio")) return;
    if (!window.confirm(`Remover ${evento.entidade === "upload" ? "os dados da planilha" : "o relatório"} #${evento.entidade_id} do portal? O histórico será preservado. A retirada será aplicada ao concluir o processamento.`)) return;
    setRemovendo(true);
    setAviso("");
    setErroAcao("");
    try {
      const resposta = await api.retirar(evento.entidade, evento.entidade_id);
      setAviso(resposta.mensagem);
      setTentativa(t => t + 1);
    } catch (falha) { setErroAcao(falha instanceof Error ? falha.message : "Não foi possível solicitar a retirada."); }
    finally { setRemovendo(false); }
  }

  const [tentativa, setTentativa] = useState(0);

  useEffect(() => {
    // Com filtro trocado rapidamente, uma resposta antiga pode chegar depois da atual: ela é
    // descartada para a tabela nunca mostrar eventos de um filtro que já não está selecionado.
    let vigente = true;
    setEstado({ status: "carregando" });
    api
      .listar({ entidade: entidade || undefined, deslocamento, limite: POR_PAGINA })
      .then((pagina) => vigente && setEstado({ status: "ok", pagina }))
      .catch((falha: Error) => vigente && setEstado({ status: "erro", mensagem: falha.message }));
    return () => {
      vigente = false;
    };
  }, [api, entidade, deslocamento, tentativa]);

  const total = estado.status === "ok" ? estado.pagina.total : 0;
  const botao =
    "min-h-11 rounded-lg border border-outline-variant bg-white px-4 text-sm font-semibold text-primary disabled:opacity-50";

  return (
    <section aria-labelledby="titulo-trilha" className="rounded-xl border border-outline-variant bg-white p-4 md:p-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id="titulo-trilha" className="text-xl font-semibold">Histórico de publicações</h2>
        <label className="space-y-1 text-xs font-semibold text-on-surface-variant">
          Mostrar
          <select
            className="min-h-11 w-full rounded-lg border border-outline-variant bg-white px-3 text-sm text-on-surface"
            value={entidade}
            onChange={(e) => {
              setEntidade(e.target.value as EntidadeAuditada | "");
              setDeslocamento(0);
            }}
          >
            {FILTROS.map((f) => (
              <option key={f.valor} value={f.valor}>{f.rotulo}</option>
            ))}
          </select>
        </label>
      </div>

      <PublicarAgora publicar={api.publicar} />
      {aviso && <p role="status" className="mt-4">{aviso}</p>}
      {erroAcao && <p role="alert" className="mt-4">{erroAcao}</p>}
      <div className="mt-4">
        {estado.status === "carregando" ? (
          <Carregando rotulo="Carregando auditoria" className="h-48" />
        ) : estado.status === "erro" ? (
          <Erro mensagem={estado.mensagem} aoTentarNovamente={() => setTentativa((t) => t + 1)} />
        ) : estado.pagina.itens.length === 0 ? (
          <Vazio>Nenhum evento registrado{entidade ? " para este filtro" : ""} ainda.</Vazio>
        ) : (
          // A tabela rola sozinha em telas estreitas, sem rolagem horizontal da página.
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <caption className="sr-only">Eventos de auditoria, do mais recente para o mais antigo</caption>
              <thead>
                <tr className="border-b border-outline-variant whitespace-nowrap text-on-surface-variant">
                  <th scope="col" className="py-2 pr-4 font-semibold">Quando</th>
                  <th scope="col" className="py-2 pr-4 font-semibold">Quem</th>
                  <th scope="col" className="py-2 pr-4 font-semibold">Ação</th>
                  <th scope="col" className="py-2 pr-4 font-semibold">Item</th>
                  <th scope="col" className="py-2 font-semibold">Detalhes</th>
                  <th scope="col" className="py-2 font-semibold">Remoção</th>
                </tr>
              </thead>
              <tbody>
                {estado.pagina.itens.map((evento) => (
                  <tr key={evento.id} className="border-b border-outline-variant/50 align-top">
                    <td className="py-2 pr-4 whitespace-nowrap">{dataHora.format(new Date(evento.ocorrido_em))}</td>
                    <td className="py-2 pr-4 whitespace-nowrap">
                      {evento.autor ? (
                        <>
                          <span className="block font-semibold">{evento.autor.nome}</span>
                          <span className="block text-xs text-on-surface-variant">{evento.autor.email}</span>
                        </>
                      ) : (
                        <span className="text-on-surface-variant">Pipeline (automático)</span>
                      )}
                    </td>
                    <td className="py-2 pr-4 whitespace-nowrap">{ACOES[evento.acao] ?? evento.acao}</td>
                    <td className="py-2 pr-4 whitespace-nowrap">
                      {ENTIDADES[evento.entidade] ?? evento.entidade} {evento.entidade_id}
                    </td>
                    <td className="min-w-64 py-2 break-words text-on-surface-variant">{resumirDetalhe(evento.detalhe)}</td>
                    <td className="py-2">
                      {(evento.entidade === "upload" || evento.entidade === "relatorio") && evento.acao !== "excluiu" && evento.acao !== "retirou" && !evento.retirado && !evento.excluido && (
                        <button type="button" disabled={removendo} onClick={() => retirar(evento)} className={botao} aria-label={`Remover ${evento.entidade} ${evento.entidade_id} do portal`}>Remover do portal</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {total > POR_PAGINA && (
        <nav aria-label="Paginação da auditoria" className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-on-surface-variant">
            {deslocamento + 1}–{Math.min(deslocamento + POR_PAGINA, total)} de {total}
          </p>
          <div className="flex gap-2">
            <button type="button" className={botao} disabled={deslocamento === 0} onClick={() => setDeslocamento(Math.max(0, deslocamento - POR_PAGINA))}>
              Mais recentes
            </button>
            <button type="button" className={botao} disabled={deslocamento + POR_PAGINA >= total} onClick={() => setDeslocamento(deslocamento + POR_PAGINA)}>
              Mais antigos
            </button>
          </div>
        </nav>
      )}
    </section>
  );
}
