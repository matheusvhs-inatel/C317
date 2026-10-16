"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, apiGet, type ConsultaDe, type RespostaDe, type RotaJson } from "@/lib/api";

export type Estado<T> =
  | { status: "carregando" }
  | { status: "erro"; erro: Error }
  | { status: "ok"; dados: T };

const CARREGANDO = { status: "carregando" } as const;

/**
 * Consulta um endpoint GET e devolve o estado (carregando, erro ou ok) e `recarregar`.
 * O tipo dos dados e dos `params` vem do contrato OpenAPI da rota.
 * Passe `caminho = null` para não consultar (por exemplo, enquanto falta um parâmetro).
 * `params` entra nas dependências por valor, então pode ser um objeto novo a cada render.
 */
export function useApi<R extends RotaJson>(caminho: R | null, params?: ConsultaDe<R>) {
  type T = RespostaDe<R>;
  const parametros = JSON.stringify(params ?? {});
  const chave = caminho === null ? null : `${caminho}?${parametros}`;
  const [resultado, setResultado] = useState<{ chave: string | null; estado: Estado<T> }>({ chave: null, estado: CARREGANDO });
  const [tentativa, setTentativa] = useState(0);

  useEffect(() => {
    if (caminho === null) return;
    const controlador = new AbortController();
    setResultado({ chave, estado: CARREGANDO });
    apiGet(caminho, JSON.parse(parametros) as ConsultaDe<R>, { signal: controlador.signal })
      .then((dados) => setResultado({ chave, estado: { status: "ok", dados } }))
      .catch((erro: unknown) => {
        if (controlador.signal.aborted) return;
        setResultado({ chave, estado: { status: "erro", erro: erro instanceof Error ? erro : new Error(String(erro)) } });
      });
    return () => controlador.abort();
  }, [caminho, parametros, chave, tentativa]);

  const recarregar = useCallback(() => setTentativa((n) => n + 1), []);
  // O efeito só roda depois da pintura: sem esta checagem, o render logo após mudar os parâmetros
  // mostraria os dados da consulta anterior com os rótulos da nova.
  const estado: Estado<T> = resultado.chave === chave ? resultado.estado : CARREGANDO;
  return { estado, recarregar };
}

/** Erro 404 da API (por exemplo, `/meta/atualizacao` antes da primeira publicação). */
export function ehNaoEncontrado(erro: Error) {
  return erro instanceof ApiError && erro.status === 404;
}
