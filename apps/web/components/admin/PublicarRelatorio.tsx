"use client";

import { useRef, useState } from "react";

export type DadosRelatorio = { numero: number; ano: number; titulo: string; resumo: string; tags: string[]; arquivo: File };
export type RelatoriosAdminApi = { enviar: (dados: DadosRelatorio) => Promise<{ id: number }> };
const campo = "min-h-11 w-full rounded-lg border border-outline bg-white px-3 py-2 text-base";

/** O layout autenticado da #29 injeta o adaptador; nenhuma credencial é persistida aqui. */
export function PublicarRelatorio({ api }: { api: RelatoriosAdminApi }) {
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState("");
  const [recebido, setRecebido] = useState<number | null>(null);
  const formRef = useRef<HTMLFormElement>(null);
  async function enviar(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (enviando) return;
    const dados = new FormData(event.currentTarget);
    const arquivo = dados.get("arquivo");
    const titulo = String(dados.get("titulo") ?? "").trim();
    const numero = Number(dados.get("numero"));
    const ano = Number(dados.get("ano"));
    if (!titulo || !Number.isInteger(numero) || numero < 1 || !Number.isInteger(ano) || ano < 1900 || ano > 2100) {
      setErro("Confira o título, o número inteiro positivo e o ano do relatório."); return;
    }
    if (!(arquivo instanceof File) || arquivo.size === 0 || !/\.pdf$/i.test(arquivo.name)) {
      setErro("Escolha um arquivo PDF não vazio."); return;
    }
    setEnviando(true); setErro(""); setRecebido(null);
    try {
      const r = await api.enviar({ numero, ano, titulo, resumo: String(dados.get("resumo") ?? "").trim(),
        tags: [...new Set(String(dados.get("tags") ?? "").split(",").map((s) => s.trim()).filter(Boolean))], arquivo });
      setRecebido(r.id); formRef.current?.reset();
    } catch (e) { setErro(e instanceof Error ? e.message : "Não foi possível enviar o relatório. Tente novamente."); }
    finally { setEnviando(false); }
  }
  return (
    <section aria-labelledby="titulo-pdf" className="rounded-xl border border-outline-variant bg-white p-4 md:p-6">
      <h2 id="titulo-pdf" className="text-xl font-semibold">Publicar relatório em PDF</h2>
      <p className="mt-2 text-sm text-on-surface-variant">Confira o documento e os metadados. O relatório só aparece no portal após a publicação pelo pipeline.</p>
      <form ref={formRef} onSubmit={enviar} className="mt-4 space-y-4" aria-busy={enviando}>
        <fieldset disabled={enviando} className="space-y-4">
          <legend className="sr-only">Documento e metadados</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1 font-semibold">Número<input name="numero" className={campo} type="number" min={1} step={1} required /></label>
            <label className="block space-y-1 font-semibold">Ano<input name="ano" className={campo} type="number" min={1900} max={2100} step={1} required /></label>
          </div>
          <label className="block space-y-1 font-semibold">Título<input name="titulo" className={campo} required /></label>
          <label className="block space-y-1 font-semibold">Resumo (opcional)<textarea name="resumo" className={campo} rows={3} /></label>
          <label className="block space-y-1 font-semibold">Temas (opcional)<input name="tags" className={campo} aria-describedby="ajuda-temas" /></label>
          <p id="ajuda-temas" className="text-sm text-on-surface-variant">Separe os temas por vírgula. Exemplo: hospedagem, eventos.</p>
          <label className="block space-y-1 font-semibold">Arquivo PDF<input name="arquivo" className={campo} type="file" accept=".pdf,application/pdf" required aria-describedby="ajuda-pdf" /></label>
          <p id="ajuda-pdf" className="text-sm text-on-surface-variant">Envie a versão final, sem informações pessoais que não devam ser públicas. A validação definitiva do arquivo é feita pelo servidor.</p>
          <button type="submit" className="min-h-11 rounded-lg bg-primary px-4 py-2 font-semibold text-white disabled:opacity-50">{enviando ? "Enviando relatório…" : "Enviar relatório para publicação"}</button>
        </fieldset>
      </form>
      {erro ? <p role="alert" className="mt-4 rounded-lg bg-error-container p-4 text-on-surface">{erro}</p> : null}
      {recebido !== null ? <p role="status" className="mt-4 rounded-lg bg-surface-low p-4">Relatório #{recebido} recebido. Aguarde a publicação pelo pipeline e confira depois a listagem e o download no portal.</p> : null}
    </section>
  );
}
