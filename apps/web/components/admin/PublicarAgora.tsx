"use client";

import { useState } from "react";
import type { ResultadoPublicacao } from "@/lib/admin/auditoria";

export function PublicarAgora({ publicar }: { publicar: () => Promise<ResultadoPublicacao> }) {
  const [ocupado, setOcupado] = useState(false);
  const [mensagem, setMensagem] = useState("");
  const [erro, setErro] = useState("");
  async function solicitar() {
    if (ocupado) return;
    setOcupado(true);
    setMensagem("");
    setErro("");
    try { setMensagem((await publicar()).mensagem); }
    catch (falha) { setErro(falha instanceof Error ? falha.message : "Não foi possível solicitar a publicação."); }
    finally { setOcupado(false); }
  }
  return <div className="mt-4 space-y-2">
    <button type="button" disabled={ocupado} onClick={solicitar} className="min-h-11 rounded-lg bg-primary px-4 py-2 font-semibold text-white disabled:opacity-50">
      {ocupado ? "Solicitando publicação…" : "Publicar agora"}
    </button>
    <p className="text-sm text-on-surface-variant">Atualiza o portal com os relatórios recebidos e as retiradas solicitadas. Acompanhe o resultado em Execuções.</p>
    {mensagem && <p role="status">{mensagem}</p>}
    {erro && <p role="alert">{erro}</p>}
  </div>;
}
