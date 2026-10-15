const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

const numero = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });
const numeroCompacto = new Intl.NumberFormat("pt-BR", { notation: "compact", maximumFractionDigits: 1 });
const percentualSinal = new Intl.NumberFormat("pt-BR", {
  maximumFractionDigits: 1,
  minimumFractionDigits: 1,
  signDisplay: "exceptZero",
});

/** Divide "YYYY-MM-DD" sem passar por `Date`, que deslocaria o dia por causa do fuso horário. */
function partesData(iso: string) {
  const [ano, mes, dia] = iso.slice(0, 10).split("-").map(Number);
  return { ano, mes, dia };
}

export function formatarNumero(valor: number | null | undefined) {
  return valor === null || valor === undefined ? "—" : numero.format(valor);
}

export function formatarNumeroCompacto(valor: number) {
  return numeroCompacto.format(valor);
}

/** Valor com a unidade do catálogo: "%" gruda no número, as demais ficam em texto separado. */
export function valorEUnidade(valor: number | null | undefined, unidade: string) {
  return { texto: formatarNumero(valor), sufixo: unidade === "%" ? "%" : "", unidade: unidade === "%" ? "" : unidade };
}

/** `variacao_pct` já é percentual: 13.7 -> "+13,7%". */
export function formatarVariacao(variacaoPct: number | null | undefined) {
  return variacaoPct === null || variacaoPct === undefined ? null : `${percentualSinal.format(variacaoPct)}%`;
}

/** Rótulo do período conforme a periodicidade do indicador (mensal -> "ago/2026", anual -> "2025"). */
export function formatarPeriodo(iso: string | null | undefined, periodicidade?: string) {
  if (!iso) return "—";
  const { ano, mes, dia } = partesData(iso);
  if (periodicidade === "anual") return String(ano);
  if (periodicidade === "mensal") return `${MESES[mes - 1]}/${ano}`;
  return `${String(dia).padStart(2, "0")}/${String(mes).padStart(2, "0")}/${ano}`;
}

/** Data e hora da publicação (timestamptz) na hora de Brasília: "01/10/2026". */
export function formatarDataPublicacao(iso: string | null | undefined) {
  if (!iso) return "indisponível";
  const data = new Date(iso);
  if (Number.isNaN(data.getTime())) return "indisponível";
  return data.toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" });
}

/** Nome legível de um setor: "agencias_viagem" -> "Agencias viagem"; "total" -> "Total". */
export function rotuloSetor(setor: string) {
  const texto = setor.replace(/_/g, " ");
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}
