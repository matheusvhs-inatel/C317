/**
 * Nomes curtos para os modelos do contrato OpenAPI, usados pelos componentes.
 * A definição vem de `api-schema.d.ts`, gerado a partir de `apps/api/openapi.json`
 * (`npm run api:tipos`): para mudar um campo, mude o schema Pydantic da API e regenere.
 */
import type { components } from "@/lib/api-schema";

type Modelos = components["schemas"];

export type Indicador = Modelos["Indicador"];

/**
 * `variacao_pct` vem em PERCENTUAL (13.7 = 13,7%), não em fração.
 * `periodo_ref` é uma data YYYY-MM-DD (primeiro dia do período).
 */
export type ResumoCard = Modelos["ResumoCard"];

/** `periodo` é uma data YYYY-MM-DD (primeiro dia do período). */
export type PontoSerie = Modelos["PontoSerie"];

export type Atualizacao = Modelos["Atualizacao"];

export type Relatorio = Modelos["Relatorio"];
