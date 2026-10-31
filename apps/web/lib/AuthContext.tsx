"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { ApiError } from "@/lib/api";
import {
  SessaoInvalida,
  buscarUsuario,
  entrar,
  lerSessao,
  limparSessao,
  salvarSessao,
  urlDaApiAdmin,
  type Sessao,
} from "@/lib/auth";

type Status = "carregando" | "anonimo" | "autenticado";
export type MotivoSaida = "expirada" | null;

type Contexto = {
  status: Status;
  sessao: Sessao | null;
  /** Por que a sessão terminou. A tela de login usa para avisar "Sessão expirada". */
  motivoSaida: MotivoSaida;
  entrarComSenha: (email: string, senha: string) => Promise<void>;
  sair: (motivo?: "expirada") => void;
  /** Requisição autenticada a `/api/v1<caminho>`. Em 401 encerra a sessão como expirada. */
  buscarAdmin: <T,>(caminho: string, init?: RequestInit) => Promise<T>;
};

const AuthContext = createContext<Contexto | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [sessao, setSessao] = useState<Sessao | null>(null);
  const [status, setStatus] = useState<Status>("carregando");
  const [motivoSaida, setMotivoSaida] = useState<MotivoSaida>(null);
  const sessaoRef = useRef<Sessao | null>(null);

  const aplicar = useCallback((nova: Sessao | null) => {
    sessaoRef.current = nova;
    setSessao(nova);
    setStatus(nova ? "autenticado" : "anonimo");
    if (nova) setMotivoSaida(null);
  }, []);

  // Só apaga e muda o estado: quem redireciona é a guarda de rota (ou a tela de login).
  const sair = useCallback(
    (motivo?: "expirada") => {
      limparSessao();
      setMotivoSaida(motivo ?? null);
      aplicar(null);
    },
    [aplicar],
  );

  // Ao abrir a página: recupera a sessão em memória e confirma no servidor que o token ainda vale
  // (pode ter sido revogado, o usuário pode ter sido desativado ou o segredo trocado).
  useEffect(() => {
    const salva = lerSessao();
    if (!salva) limparSessao();
    if (!salva) {
      aplicar(null);
      return;
    }
    aplicar(salva);
    const controlador = new AbortController();
    buscarUsuario(salva.token, controlador.signal)
      .then((usuario) => {
        const atualizada = { ...salva, usuario };
        salvarSessao(atualizada);
        aplicar(atualizada);
      })
      .catch((erro: unknown) => {
        // Só o 401 encerra a sessão. Com a API fora do ar, o painel segue com os dados em memória.
        if (erro instanceof SessaoInvalida) sair("expirada");
      });
    return () => controlador.abort();
  }, [aplicar, sair]);

  // Expiração: encerra no instante certo e também ao voltar para uma aba que ficou em segundo plano
  // (o navegador atrasa temporizadores de abas inativas e de computadores suspensos).
  useEffect(() => {
    if (!sessao) return;
    const { expiraEm } = sessao;
    const temporizador = window.setTimeout(() => sair("expirada"), Math.max(expiraEm - Date.now(), 0));
    const aoVoltar = () => {
      if (document.visibilityState === "visible" && Date.now() >= expiraEm) sair("expirada");
    };
    document.addEventListener("visibilitychange", aoVoltar);
    return () => {
      window.clearTimeout(temporizador);
      document.removeEventListener("visibilitychange", aoVoltar);
    };
  }, [sessao, sair]);

  const entrarComSenha = useCallback(
    async (email: string, senha: string) => {
      const nova = await entrar(email, senha);
      salvarSessao(nova);
      aplicar(nova);
    },
    [aplicar],
  );

  const buscarAdmin = useCallback(
    async <T,>(caminho: string, init?: RequestInit): Promise<T> => {
      const atual = sessaoRef.current;
      if (!atual) throw new SessaoInvalida();
      const resposta = await fetch(urlDaApiAdmin(caminho), {
        ...init,
        cache: "no-store",
        headers: { Accept: "application/json", ...init?.headers, Authorization: `Bearer ${atual.token}` },
      });
      if (resposta.status === 401) {
        sair("expirada");
        throw new SessaoInvalida();
      }
      if (!resposta.ok) throw new ApiError(resposta.status, `Falha ao consultar ${caminho} (${resposta.status})`);
      if (resposta.status === 204) return undefined as T;
      return (await resposta.json()) as T;
    },
    [sair],
  );

  const valor = useMemo<Contexto>(
    () => ({ status, sessao, motivoSaida, entrarComSenha, sair, buscarAdmin }),
    [status, sessao, motivoSaida, entrarComSenha, sair, buscarAdmin],
  );

  return <AuthContext.Provider value={valor}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const contexto = useContext(AuthContext);
  if (!contexto) throw new Error("useAuth deve ser usado dentro de <AuthProvider>");
  return contexto;
}
