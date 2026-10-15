/**
 * Tipos das respostas da API (apps/api/schemas). Mantenha sincronizado com o OpenAPI:
 * http://localhost:8000/openapi.json
 */

export type Indicador = {
  indicador_id: string;
  nome: string;
  unidade: string;
  descricao: string | null;
  fonte: string;
  metodologia: string | null;
  periodicidade: string;
};

/** `variacao_pct` vem em PERCENTUAL (13.7 = 13,7%), não em fração. */
export type ResumoCard = {
  indicador_id: string;
  valor_atual: number | null;
  variacao_pct: number | null;
  /** Data completa no formato YYYY-MM-DD (primeiro dia do período). */
  periodo_ref: string | null;
};

export type PontoSerie = {
  indicador_id: string;
  /** YYYY-MM-DD (primeiro dia do período). */
  periodo: string;
  setor: string;
  valor: number | null;
  fonte: string;
  atualizado_em: string;
};

export type Atualizacao = {
  versao: string;
  gerado_em: string;
};

export type Relatorio = {
  id: number;
  numero: number;
  ano: number;
  titulo: string;
  resumo: string | null;
  tags: string[];
};
