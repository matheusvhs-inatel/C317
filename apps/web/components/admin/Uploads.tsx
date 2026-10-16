"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type TipoDado = "hospedagem" | "emprego" | "empresas" | "fluxo";
export type Upload = {
  id: number; nome_arquivo: string; tipo_dado: TipoDado;
  status: "rascunho" | "em_revisao" | "publicado" | "rejeitado";
  linhas_aceitas: number; linhas_rejeitadas: number; enviado_em: string;
  rejeicoes?: { linha: number; motivo: string }[];
};
/** A sessão autenticada do painel fornece este adaptador; o componente não guarda JWT. */
export type UploadsApi = {
  listar: (signal?: AbortSignal) => Promise<Upload[]>;
  enviar: (tipo: TipoDado, arquivo: File) => Promise<Upload>;
  publicar: (id: number) => Promise<void>;
};
const TIPOS: Record<TipoDado, string> = { hospedagem: "Hospedagem", emprego: "Emprego", empresas: "Empresas", fluxo: "Fluxo de visitantes" };
const STATUS = { rascunho: "Rascunho", em_revisao: "Em revisão", publicado: "Publicado", rejeitado: "Rejeitado" };
const campo = "min-h-11 w-full rounded-lg border border-outline bg-white px-3 py-2 text-base";
const botao = "min-h-11 rounded-lg bg-primary px-4 py-2 font-semibold text-white disabled:opacity-50";

export function Uploads({ api }: { api: UploadsApi }) {
  const [tipo, setTipo] = useState<TipoDado>("hospedagem");
  const [lista, setLista] = useState<Upload[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [enviando, setEnviando] = useState(false);
  const [publicando, setPublicando] = useState<number | null>(null);
  const [confirmar, setConfirmar] = useState<number | null>(null);
  const [enfileirados, setEnfileirados] = useState<number[]>([]);
  const [resultado, setResultado] = useState<Upload | null>(null);
  const [erro, setErro] = useState("");
  const [aviso, setAviso] = useState("");
  const arquivoRef = useRef<HTMLInputElement>(null);
  const ocupado = enviando || publicando !== null;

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
    setEnviando(true); setErro(""); setAviso(""); setResultado(null);
    try {
      const recebido = await api.enviar(tipo, arquivo);
      setResultado(recebido);
      setAviso(`Arquivo recebido: ${recebido.linhas_aceitas} linhas aceitas e ${recebido.linhas_rejeitadas} rejeitadas. Confira a validação antes de publicar.`);
      if (arquivoRef.current) arquivoRef.current.value = "";
      await carregar();
    } catch (e) { setErro(e instanceof Error ? e.message : "Não foi possível enviar a planilha. Tente novamente."); }
    finally { setEnviando(false); }
  }

  async function publicar(id: number) {
    if (ocupado || enfileirados.includes(id)) return;
    setPublicando(id); setErro(""); setAviso("");
    try {
      await api.publicar(id);
      setEnfileirados((ids) => [...ids, id]); setConfirmar(null);
      setAviso("Publicação solicitada. O portal só muda após o pipeline concluir com sucesso.");
      await carregar();
    } catch (e) { setErro(e instanceof Error ? e.message : "Não foi possível solicitar a publicação. Tente novamente."); }
    finally { setPublicando(null); }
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
      {resultado && resultado.linhas_rejeitadas > 0 ? (
        <section aria-labelledby="titulo-rejeicoes">
          <h2 id="titulo-rejeicoes" className="text-xl font-semibold">Linhas rejeitadas</h2>
          {resultado.rejeicoes?.length ? <div className="mt-3 overflow-x-auto" role="region" aria-label="Detalhes das linhas rejeitadas" tabIndex={0}>
            <table className="w-full text-left"><caption className="sr-only">Validação de {resultado.nome_arquivo}</caption>
              <thead><tr><th scope="col" className="p-2">Linha</th><th scope="col" className="p-2">Motivo</th></tr></thead>
              <tbody>{resultado.rejeicoes.map((r, n) => <tr key={`${r.linha}-${n}`} className="border-t border-outline-variant"><th scope="row" className="p-2 font-normal">{r.linha}</th><td className="p-2">{r.motivo}</td></tr>)}</tbody>
            </table>
          </div> : <p className="mt-2">O servidor informou rejeições sem detalhar as linhas. Consulte o suporte antes de publicar este arquivo.</p>}
        </section>
      ) : null}
      <section aria-labelledby="titulo-uploads">
        <div className="flex flex-wrap items-center justify-between gap-3"><h2 id="titulo-uploads" className="text-xl font-semibold">Uploads enviados</h2>
          <button type="button" className="min-h-11 px-3 font-semibold text-primary" disabled={carregando || ocupado} onClick={() => { setErro(""); void carregar(); }}>Atualizar lista</button>
        </div>
        {carregando ? <p role="status">Carregando uploads…</p> : lista.length === 0 ? <p className="mt-3">Nenhuma planilha enviada.</p> : (
          <ul className="mt-3 space-y-3">{lista.map((u) => <li key={u.id} className="rounded-xl border border-outline-variant bg-white p-4">
            <h3 className="break-all font-semibold">{u.nome_arquivo}</h3>
            <p className="mt-1 text-sm">{TIPOS[u.tipo_dado]} · {STATUS[u.status]} · {u.linhas_aceitas} aceitas · {u.linhas_rejeitadas} rejeitadas</p>
            {enfileirados.includes(u.id) ? <p className="mt-2 text-sm">Publicação solicitada; aguarde o resultado do pipeline.</p> : u.status === "em_revisao" ? confirmar === u.id ? (
              <div className="mt-3 space-y-2" role="group" aria-label={`Confirmar publicação de ${u.nome_arquivo}`}>
                <p>Solicitar a publicação de {u.nome_arquivo}? Confira as linhas rejeitadas antes de continuar.</p>
                <div className="flex flex-wrap gap-2"><button className={botao} disabled={ocupado} onClick={() => void publicar(u.id)}>{publicando === u.id ? "Solicitando…" : "Confirmar publicação"}</button>
                  <button className="min-h-11 px-4 font-semibold text-primary" disabled={ocupado} onClick={() => setConfirmar(null)}>Cancelar</button></div>
              </div>
            ) : <button className={`${botao} mt-3`} disabled={ocupado} onClick={() => setConfirmar(u.id)}>Publicar<span className="sr-only"> {u.nome_arquivo}</span></button> : null}
          </li>)}</ul>
        )}
      </section>
    </div>
  );
}
