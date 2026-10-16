/**
 * Exportação dos dados de um gráfico em CSV e JSON (UC03). Tudo acontece no navegador, a partir
 * dos pontos que o gráfico já exibe: o arquivo respeita os filtros ativos e não exige endpoint novo.
 */

const LICENCA = {
  nome: "CC BY 4.0",
  url: "https://creativecommons.org/licenses/by/4.0/deed.pt-br",
};

export type DadosExportacao = {
  indicador: { id: string; nome: string; unidade: string; periodicidade: string };
  /** Filtros aplicados ao gráfico, registrados no arquivo para quem recebe saber o recorte. */
  filtros: { setor: string; periodo: string };
  fonte: string;
  /** Data da última publicação (ISO), ou null se a API não informou. */
  atualizadoEm: string | null;
  pontos: { periodo: string; valor: number }[];
};

/** Nome do arquivo sem extensão: "ocupacao_media-total". */
export function nomeArquivo(dados: DadosExportacao) {
  return `${dados.indicador.id}-${dados.filtros.setor}`;
}

/** Aspas só quando o campo tem separador, aspas ou quebra de linha (RFC 4180). */
function campoCsv(valor: string) {
  return /[;"\r\n]/.test(valor) ? `"${valor.replace(/"/g, '""')}"` : valor;
}

/**
 * CSV no formato que o Excel em português abre direto: separador ";" e vírgula decimal. O BOM
 * no início faz o Excel reconhecer UTF-8 e exibir os acentos corretamente. Fonte, atualização e
 * licença se repetem em cada linha para o arquivo continuar tabular.
 */
export function gerarCsv(dados: DadosExportacao) {
  const cabecalho = ["indicador", "periodo", "setor", "valor", "unidade", "fonte", "atualizado_em", "licenca"];
  const linhas = dados.pontos.map((p) =>
    [
      dados.indicador.id,
      p.periodo,
      dados.filtros.setor,
      String(p.valor).replace(".", ","),
      dados.indicador.unidade,
      dados.fonte,
      dados.atualizadoEm ?? "",
      `${LICENCA.nome} (${LICENCA.url})`,
    ]
      .map(campoCsv)
      .join(";"),
  );
  return "﻿" + [cabecalho.join(";"), ...linhas].join("\r\n") + "\r\n";
}

export function gerarJson(dados: DadosExportacao) {
  return JSON.stringify(
    {
      indicador: dados.indicador,
      filtros: dados.filtros,
      fonte: dados.fonte,
      atualizado_em: dados.atualizadoEm,
      licenca: LICENCA,
      dados: dados.pontos.map((p) => ({ periodo: p.periodo, setor: dados.filtros.setor, valor: p.valor })),
    },
    null,
    2,
  );
}

/** Dispara o download de um arquivo gerado no navegador. */
export function baixarArquivo(nome: string, conteudo: string, tipo: string) {
  const url = URL.createObjectURL(new Blob([conteudo], { type: tipo }));
  const link = document.createElement("a");
  link.href = url;
  link.download = nome;
  // O Firefox só baixa se o link estiver no documento, e liberar a URL na hora pode cancelar o download.
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}
