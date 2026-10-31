"use client";

import { Trash2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/lib/api";
import type { TipoDado, Upload, UploadsApi, ValidacaoUpload } from "@/lib/admin/uploads";

const TIPOS: Record<TipoDado, string> = { hospedagem: "Hospedagem", emprego: "Emprego", empresas: "Empresas", fluxo: "Fluxo de visitantes" };
const STATUS = { rascunho: "Rascunho", em_revisao: "Em revisão", publicado: "Publicado", rejeitado: "Rejeitado" };
const campo = "min-h-11 w-full rounded-lg border border-outline bg-white px-3 py-2 text-base";
const botao = "min-h-11 rounded-lg bg-primary px-4 py-2 font-semibold text-white disabled:opacity-50";
const botaoPerigo = "min-h-11 rounded-lg bg-error px-4 py-2 font-semibold text-white disabled:opacity-50";
const botaoExcluir = "inline-flex min-h-11 items-center gap-2 rounded-lg border border-error/40 bg-error-container/50 px-4 font-semibold text-error hover:bg-error-container disabled:opacity-50";

export function Uploads({ api }: { api: UploadsApi }) {
  const [tipo, setTipo] = useState<TipoDado>("hospedagem");
  const [lista, setLista] = useState<Upload[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [enviando, setEnviando] = useState(false);
  const [publicando, setPublicando] = useState<number | null>(null);
  const [excluindo, setExcluindo] = useState<number | null>(null);
  const [confirmar, setConfirmar] = useState<number | null>(null);
  const [confirmarExclusao, setConfirmarExclusao] = useState<number | null>(null);
  const [validacoes, setValidacoes] = useState<Record<number, ValidacaoUpload>>({});
  const [detalhando, setDetalhando] = useState<number | null>(null);
  const [consultando, setConsultando] = useState<number | null>(null);
  const [cienteSemDetalhes, setCienteSemDetalhes] = useState<number | null>(null);
  const [erro, setErro] = useState("");
  const [aviso, setAviso] = useState("");
  const arquivoRef = useRef<HTMLInputElement>(null);
  const ocupado = enviando || publicando !== null || excluindo !== null;

  const carregar = useCallback(async (signal?: AbortSignal) => {
    setCarregando(true);
    try { const dados = await api.listar(signal); if (!signal?.aborted) setLista(dados); }
    catch { if (!signal?.aborted) setErro("Não foi possível carregar os uploads. Verifique a sessão e tente atualizar a lista."); }
    finally { if (!signal?.aborted) setCarregando(false); }
  }, [api]);
  useEffect(() => { const controle = new AbortController(); void carregar(controle.signal); return () => controle.abort(); }, [carregar]);

  async function enviar(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (ocupado) return;
    const arquivo = arquivoRef.current?.files?.[0];
    if (!arquivo) { setErro("Escolha uma planilha CSV ou XLSX."); return; }
    if (!/\.(csv|xlsx)$/i.test(arquivo.name)) { setErro("Use um arquivo CSV ou XLSX."); return; }
    setEnviando(true); setErro(""); setAviso(""); setConfirmar(null); setConfirmarExclusao(null); setCienteSemDetalhes(null);
    try {
      const recebido = await api.enviar(tipo, arquivo);
      setLista((uploads) => [recebido, ...uploads.filter((u) => u.id !== recebido.id)].slice(0, 200));
      setValidacoes((dados) => ({ ...dados, [recebido.id]: { upload_id: recebido.id, linhas_rejeitadas: recebido.linhas_rejeitadas, rejeicoes: recebido.rejeicoes } }));
      setDetalhando(recebido.id);
      setAviso(`Arquivo recebido: ${recebido.linhas_aceitas} linhas aceitas e ${recebido.linhas_rejeitadas} rejeitadas. Confira a validação antes de publicar.`);
      if (arquivoRef.current) arquivoRef.current.value = "";
      await carregar();
    } catch (e) { setErro(e instanceof Error ? e.message : "Não foi possível enviar a planilha. Tente novamente."); }
    finally { setEnviando(false); }
  }

  async function revisar(id: number) {
    setConfirmar(null); setConfirmarExclusao(null); setErro(""); setCienteSemDetalhes(null);
    if (detalhando === id) { setDetalhando(null); return; }
    setDetalhando(id);
    if (validacoes[id]) return;
    setConsultando(id);
    try {
      const dados = await api.validacao(id);
      setValidacoes((anteriores) => ({ ...anteriores, [id]: dados }));
    } catch (e) {
      setDetalhando(null);
      setErro(e instanceof Error ? e.message : "Não foi possível consultar a validação. Tente novamente.");
    } finally { setConsultando(null); }
  }

  function validacaoVisivel(upload: Upload) {
    const validacao = validacoes[upload.id];
    return upload.linhas_rejeitadas === 0 || (detalhando === upload.id && !!validacao &&
      (!!validacao.rejeicoes?.length || (validacao.rejeicoes === null && cienteSemDetalhes === upload.id)));
  }

  async function publicar(id: number) {
    const upload = lista.find((u) => u.id === id);
    if (ocupado || !upload || upload.execucao_ativa || !validacaoVisivel(upload)) return;
    setPublicando(id); setErro(""); setAviso("");
    try {
      const resposta = await api.publicar(id);
      setLista((uploads) => uploads.map((u) => u.id === id ? { ...u, execucao_ativa: true } : u)); setConfirmar(null);
      setAviso(`${resposta.mensagem} O portal só muda após o pipeline concluir com sucesso.`);
      await carregar();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível solicitar a publicação. Tente novamente.");
      if (e instanceof ApiError && e.status === 409) { setConfirmar(null); await carregar(); }
    }
    finally { setPublicando(null); }
  }

  async function excluir(id: number) {
    const upload = lista.find((u) => u.id === id);
    if (ocupado || !upload || upload.execucao_ativa || (upload.status !== "em_revisao" && upload.status !== "rascunho")) return;
    setExcluindo(id); setErro(""); setAviso("");
    try {
      await api.excluir(id);
      setLista((uploads) => uploads.filter((u) => u.id !== id));
      setValidacoes((dados) => { const restantes = { ...dados }; delete restantes[id]; return restantes; });
      setConfirmarExclusao(null);
      if (detalhando === id) setDetalhando(null);
      if (cienteSemDetalhes === id) setCienteSemDetalhes(null);
      setAviso(`Envio de ${upload.nome_arquivo} descartado. A planilha saiu da fila do pipeline.`);
      await carregar();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível excluir o envio. Tente novamente.");
      if (e instanceof ApiError && (e.status === 404 || e.status === 409)) { setConfirmarExclusao(null); await carregar(); }
    }
    finally { setExcluindo(null); }
  }

  return (
    <div className="space-y-6">
      <section aria-labelledby="titulo-envio" className="rounded-xl border border-outline-variant bg-white p-4 md:p-6">
        <h2 id="titulo-envio" className="text-xl font-semibold">Enviar planilha</h2>
        <p className="mt-2 text-sm text-on-surface-variant">Envie dados agregados, sem informações pessoais de hóspedes. O envio passa por validação e não publica os dados automaticamente.</p>
        <form onSubmit={enviar} className="mt-4 space-y-4" aria-busy={enviando}>
          <label className="block space-y-1 font-semibold">Tipo de dado
            <select className={campo} value={tipo} disabled={ocupado} onChange={(e) => setTipo(e.target.value as TipoDado)}>
              {Object.entries(TIPOS).map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}
            </select>
          </label>
          <a className="inline-flex min-h-11 items-center font-semibold text-primary underline" href={`/modelos/${tipo}.csv`} download>Baixar modelo de {TIPOS[tipo].toLowerCase()} (CSV)</a>
          <label className="block space-y-1 font-semibold">Planilha CSV ou XLSX
            <input ref={arquivoRef} className={campo} type="file" accept=".csv,.xlsx" disabled={ocupado} required aria-describedby="orientacao-planilha" />
          </label>
          <p id="orientacao-planilha" className="text-sm text-on-surface-variant">Use o modelo do tipo escolhido. Mantenha o cabeçalho; a validação do servidor informa as linhas que precisam de correção.</p>
          <button className={botao} disabled={ocupado} type="submit">{enviando ? "Enviando e validando…" : "Enviar para validação"}</button>
        </form>
      </section>
      {erro ? <p role="alert" className="rounded-lg bg-error-container p-4 text-on-surface">{erro}</p> : null}
      {aviso ? <p role="status" className="rounded-lg bg-surface-low p-4">{aviso}</p> : null}
      <section aria-labelledby="titulo-uploads">
        <div className="flex flex-wrap items-center justify-between gap-3"><h2 id="titulo-uploads" className="text-xl font-semibold">Uploads enviados</h2>
          <button type="button" className="min-h-11 px-3 font-semibold text-primary" disabled={carregando || ocupado} onClick={() => { setErro(""); void carregar(); }}>Atualizar lista</button>
        </div>
        {carregando ? <p role="status">Carregando uploads…</p> : lista.length === 0 ? <p className="mt-3">Nenhuma planilha enviada.</p> : (
          <ul className="mt-3 space-y-3">{lista.map((u) => {
            const rejeicoes = validacoes[u.id]?.rejeicoes;
            return <li key={u.id} className="rounded-xl border border-outline-variant bg-white p-4">
            <h3 className="break-all font-semibold">{u.nome_arquivo}</h3>
            <p className="mt-1 text-sm">{TIPOS[u.tipo_dado]} · {STATUS[u.status]} · {u.linhas_aceitas} aceitas · {u.linhas_rejeitadas} rejeitadas</p>
            {u.linhas_rejeitadas > 0 ? <>
              <button type="button" className="mt-2 min-h-11 font-semibold text-primary underline" disabled={ocupado || consultando !== null} aria-expanded={detalhando === u.id} aria-controls={`validacao-${u.id}`} onClick={() => void revisar(u.id)}>{detalhando === u.id ? "Ocultar validação" : "Ver validação"}<span className="sr-only"> de {u.nome_arquivo}</span></button>
              <section id={`validacao-${u.id}`} hidden={detalhando !== u.id} aria-labelledby={`titulo-rejeicoes-${u.id}`} className="mt-3">
                <h4 id={`titulo-rejeicoes-${u.id}`} className="font-semibold">Linhas rejeitadas</h4>
                {consultando === u.id ? <p role="status">Carregando validação…</p> : rejeicoes?.length ? <>
                  {rejeicoes.length < u.linhas_rejeitadas ? <p className="mt-2 text-sm">Mostrando {rejeicoes.length} de {u.linhas_rejeitadas} rejeições. Corrija a planilha e envie uma nova versão.</p> : null}
                  <div className="mt-3 overflow-x-auto" role="region" aria-label={`Detalhes das linhas rejeitadas de ${u.nome_arquivo}`} tabIndex={0}>
                    <table className="w-full text-left"><caption className="sr-only">Validação de {u.nome_arquivo}</caption>
                      <thead><tr><th scope="col" className="p-2">Linha</th><th scope="col" className="p-2">Motivo</th></tr></thead>
                      <tbody>{rejeicoes.map((r, n) => <tr key={`${r.linha}-${n}`} className="border-t border-outline-variant"><th scope="row" className="p-2 font-normal">{r.linha}</th><td className="p-2">{r.motivo}</td></tr>)}</tbody>
                    </table>
                  </div>
                </> : rejeicoes === null ? <>
                  <p className="mt-2">Os motivos da validação deste envio antigo não estão disponíveis. Reenvie a planilha para validar novamente ou confirme que deseja publicar sem esses detalhes.</p>
                  {u.status === "em_revisao" && !u.execucao_ativa ? <label className="mt-2 flex min-h-11 items-center gap-2">
                    <input type="checkbox" checked={cienteSemDetalhes === u.id} disabled={ocupado} onChange={(e) => { setCienteSemDetalhes(e.target.checked ? u.id : null); setConfirmar(null); }} />
                    Estou ciente de que os motivos de rejeição de {u.nome_arquivo} não estão disponíveis.
                  </label> : null}
                </> : <p className="mt-2">Os motivos da validação deste envio não estão disponíveis. Consulte o suporte antes de publicar este arquivo.</p>}
              </section>
            </> : null}
            {u.execucao_ativa && u.status === "em_revisao" ? <p className="mt-2 text-sm">Publicação solicitada; aguarde o resultado do pipeline.</p>
            : (u.status === "em_revisao" || u.status === "rascunho") && !u.execucao_ativa ? confirmar === u.id ? (
              <div className="mt-3 space-y-2" role="group" aria-label={`Confirmar publicação de ${u.nome_arquivo}`}>
                <p>Solicitar a publicação de {u.nome_arquivo}? {rejeicoes === null ? "Os motivos das linhas rejeitadas não estão disponíveis. Confirma a publicação sem esses detalhes?" : "Confira as linhas rejeitadas antes de continuar."}</p>
                <div className="flex flex-wrap gap-2"><button className={botao} disabled={ocupado || !validacaoVisivel(u)} onClick={() => void publicar(u.id)}>{publicando === u.id ? "Solicitando…" : "Confirmar publicação"}</button>
                  <button className="min-h-11 px-4 font-semibold text-primary" disabled={ocupado} onClick={() => setConfirmar(null)}>Cancelar</button></div>
              </div>
            ) : confirmarExclusao === u.id ? (
              <div className="mt-3 space-y-2" role="group" aria-label={`Confirmar exclusão de ${u.nome_arquivo}`}>
                <p>Descartar o envio de {u.nome_arquivo}? A planilha sai da fila do pipeline e o registro é apagado. Esta ação não pode ser desfeita.</p>
                <div className="flex flex-wrap gap-2"><button className={botaoPerigo} disabled={ocupado} onClick={() => void excluir(u.id)}>{excluindo === u.id ? "Excluindo…" : "Confirmar exclusão"}</button>
                  <button className="min-h-11 px-4 font-semibold text-primary" disabled={ocupado} onClick={() => setConfirmarExclusao(null)}>Cancelar</button></div>
              </div>
            ) : <>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                {u.status === "em_revisao" ? <button className={botao} disabled={ocupado || !validacaoVisivel(u)} onClick={() => { setConfirmar(u.id); setConfirmarExclusao(null); }}>Publicar<span className="sr-only"> {u.nome_arquivo}</span></button> : null}
                <button type="button" className={botaoExcluir} disabled={ocupado} onClick={() => { setConfirmarExclusao(u.id); setConfirmar(null); }}>
                  <Trash2 aria-hidden className="size-4" /> Excluir envio<span className="sr-only"> de {u.nome_arquivo}</span>
                </button>
              </div>
              {u.status === "em_revisao" && !validacaoVisivel(u) ? <p className="mt-2 text-sm">Consulte a validação deste arquivo antes de publicar.</p> : null}
            </> : null}
          </li>;
          })}</ul>
        )}
      </section>
    </div>
  );
}
