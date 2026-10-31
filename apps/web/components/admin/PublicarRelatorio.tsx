"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

export type DadosRelatorio = { numero: number; ano: number; titulo: string; resumo: string; tags: string[]; arquivo: File };
export type RelatoriosAdminApi = { enviar: (dados: DadosRelatorio) => Promise<{ id: number }> };
const campo = "min-h-11 w-full rounded-lg border border-outline bg-white px-3 py-2 text-base";

const NUMERO_MAX = 2147483647;
const ANO_MIN = 1900;
const ANO_MAX = 2100;
const TITULO_MAX = 250;
const RESUMO_MAX = 5000;
const TEMAS_MAX = 20;
const TEMA_MAX = 80;

/** Separa por vírgula, apara espaços e remove duplicados ignorando caixa (o primeiro vence). */
function tratarTemas(bruto: string): string[] {
  const vistos = new Set<string>();
  const temas: string[] = [];
  for (const tema of bruto.split(",").map((s) => s.trim()).filter(Boolean)) {
    const chave = tema.toLocaleLowerCase("pt-BR");
    if (!vistos.has(chave)) {
      vistos.add(chave);
      temas.push(tema);
    }
  }
  return temas;
}

/** O layout autenticado injeta o adaptador; nenhuma credencial é persistida aqui. */
export function PublicarRelatorio({ api }: { api: RelatoriosAdminApi }) {
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState("");
  const [recebido, setRecebido] = useState<number | null>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const alertaRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    if (erro) alertaRef.current?.focus();
  }, [erro]);

  function falhar(mensagem: string) {
    setErro(mensagem);
  }

  async function enviar(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (enviando) return;
    // Toda nova tentativa limpa avisos antigos, inclusive quando a validação barra.
    setErro("");
    setRecebido(null);
    const dados = new FormData(event.currentTarget);
    const arquivo = dados.get("arquivo");
    const titulo = String(dados.get("titulo") ?? "").trim();
    const resumo = String(dados.get("resumo") ?? "").trim();
    const numero = Number(dados.get("numero"));
    const ano = Number(dados.get("ano"));
    const temas = tratarTemas(String(dados.get("tags") ?? ""));
    if (!titulo || titulo.length > TITULO_MAX) {
      return falhar("Informe um título de até 250 caracteres.");
    }
    if (!Number.isInteger(numero) || numero < 1 || numero > NUMERO_MAX) {
      return falhar("O número deve ser um inteiro entre 1 e 2147483647.");
    }
    if (!Number.isInteger(ano) || ano < ANO_MIN || ano > ANO_MAX) {
      return falhar("O ano deve ser um inteiro entre 1900 e 2100.");
    }
    if (resumo.length > RESUMO_MAX) {
      return falhar("O resumo deve ter no máximo 5000 caracteres.");
    }
    if (temas.length > TEMAS_MAX || temas.some((t) => t.length > TEMA_MAX)) {
      return falhar("Use até 20 temas, cada um com no máximo 80 caracteres.");
    }
    if (!(arquivo instanceof File) || arquivo.size === 0 || !/\.pdf$/i.test(arquivo.name)) {
      return falhar("Escolha um arquivo PDF não vazio.");
    }
    setEnviando(true);
    try {
      const r = await api.enviar({ numero, ano, titulo, resumo, tags: temas, arquivo });
      setRecebido(r.id);
      formRef.current?.reset();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível enviar o relatório. Tente novamente.");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <section aria-labelledby="titulo-pdf" className="rounded-xl border border-outline-variant bg-white p-4 md:p-6">
      <h2 id="titulo-pdf" className="text-xl font-semibold">Publicar relatório em PDF</h2>
      <p className="mt-2 text-sm text-on-surface-variant">Confira o documento e os metadados. O relatório só aparece no portal após a publicação pelo pipeline.</p>
      <form ref={formRef} onSubmit={enviar} className="mt-4 space-y-4" aria-busy={enviando} noValidate>
        <fieldset disabled={enviando} className="space-y-4">
          <legend className="sr-only">Documento e metadados</legend>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block space-y-1 font-semibold">Número<input name="numero" className={campo} type="number" min={1} max={NUMERO_MAX} step={1} required /></label>
            <label className="block space-y-1 font-semibold">Ano<input name="ano" className={campo} type="number" min={ANO_MIN} max={ANO_MAX} step={1} required /></label>
          </div>
          <label className="block space-y-1 font-semibold">Título<input name="titulo" className={campo} maxLength={TITULO_MAX} required /></label>
          <label className="block space-y-1 font-semibold">Resumo (opcional)<textarea name="resumo" className={campo} rows={3} maxLength={RESUMO_MAX} /></label>
          <label className="block space-y-1 font-semibold">Temas (opcional)<input name="tags" className={campo} aria-describedby="ajuda-temas" /></label>
          <p id="ajuda-temas" className="text-sm text-on-surface-variant">Separe os temas por vírgula (até 20, com no máximo 80 caracteres cada). Exemplo: hospedagem, eventos.</p>
          <label className="block space-y-1 font-semibold">Arquivo PDF<input name="arquivo" className={campo} type="file" accept=".pdf,application/pdf" required aria-describedby="ajuda-pdf" /></label>
          <p id="ajuda-pdf" className="text-sm text-on-surface-variant">Envie a versão final, sem informações pessoais que não devam ser públicas. O tamanho máximo e a validação definitiva do arquivo são conferidos pelo servidor.</p>
          <button type="submit" className="min-h-11 rounded-lg bg-primary px-4 py-2 font-semibold text-white disabled:opacity-50">{enviando ? "Enviando relatório…" : "Enviar relatório para publicação"}</button>
        </fieldset>
      </form>
      {erro ? <p ref={alertaRef} tabIndex={-1} role="alert" className="mt-4 rounded-lg bg-error-container p-4 text-on-surface">{erro}</p> : null}
      {recebido !== null ? (
        <p role="status" className="mt-4 rounded-lg bg-surface-low p-4">
          Relatório #{recebido} recebido. Clique em Publicar agora abaixo para iniciar a atualização e{" "}
          <Link href="/relatorios" className="font-semibold text-primary underline">confira a listagem pública</Link>.
        </p>
      ) : null}
    </section>
  );
}
