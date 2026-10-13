"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, apiGet } from "@/lib/api";

export type Estado<T> =
  | { status: "carregando" }
  | { status: "erro"; erro: Error }
  | { status: "ok"; dados: T };

/**
 * Consulta um endpoint GET e devolve o estado (carregando, erro ou ok) e `recarregar`.
 * Passe `caminho = null` para não consultar (por exemplo, enquanto falta um parâmetro).
 * `params` entra nas dependências por valor, então pode ser um objeto novo a cada render.
 */
export function useApi<T>(caminho: string | null, params?: Record<string, string | number | undefined | null>) {
  const [estado, setEstado] = useState<Estado<T>>({ status: "carregando" });
  const [tentativa, setTentativa] = useState(0);
  const chave = JSON.stringify(params ?? {});

  useEffect(() => {
    if (caminho === null) return;
    const controlador = new AbortController();
    setEstado({ status: "carregando" });
    apiGet<T>(caminho, JSON.parse(chave), { signal: controlador.signal })
      .then((dados) => setEstado({ status: "ok", dados }))
      .catch((erro: unknown) => {
        if (controlador.signal.aborted) return;
        setEstado({ status: "erro", erro: erro instanceof Error ? erro : new Error(String(erro)) });
      });
    return () => controlador.abort();
  }, [caminho, chave, tentativa]);

  const recarregar = useCallback(() => setTentativa((n) => n + 1), []);
  return { estado, recarregar };
}

/** Erro 404 da API (por exemplo, `/meta/atualizacao` antes da primeira publicação). */
export function ehNaoEncontrado(erro: Error) {
  return erro instanceof ApiError && erro.status === 404;
}
