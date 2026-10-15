"use client";

import { Download } from "lucide-react";
import { baixarArquivo, type DadosExportacao, gerarCsv, gerarJson, nomeArquivo } from "@/lib/exportar";

const botao =
  "inline-flex min-h-11 items-center gap-2 rounded-lg border border-outline-variant bg-surface-low px-4 text-sm font-semibold text-primary hover:bg-surface-container";

/** Botões de download dos dados de um gráfico (UC03). Reutilizável em qualquer gráfico do portal. */
export function ExportarDados({ dados }: { dados: DadosExportacao }) {
  const nome = nomeArquivo(dados);
  return (
    <div role="group" aria-label={`Exportar dados de ${dados.indicador.nome}`} className="flex flex-wrap gap-2">
      <button
        type="button"
        className={botao}
        onClick={() => baixarArquivo(`${nome}.csv`, gerarCsv(dados), "text/csv;charset=utf-8")}
      >
        <Download aria-hidden className="size-4" />
        Exportar CSV
      </button>
      <button
        type="button"
        className={botao}
        onClick={() => baixarArquivo(`${nome}.json`, gerarJson(dados), "application/json")}
      >
        <Download aria-hidden className="size-4" />
        Exportar JSON
      </button>
    </div>
  );
}
