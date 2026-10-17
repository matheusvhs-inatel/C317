"use client";

import { Download } from "lucide-react";
import { baixarArquivo, type DadosExportacao, gerarCsv, gerarJson, nomeArquivo } from "@/lib/exportar";

const botao = "export-button";

/** Botões de download dos dados de um gráfico (UC03). Reutilizável em qualquer gráfico do portal. */
export function ExportarDados({ dados }: { dados: DadosExportacao }) {
  const nome = nomeArquivo(dados);
  return (
    <div role="group" aria-label={`Exportar dados de ${dados.indicador.nome}`} className="export-actions">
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
