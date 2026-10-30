/**
 * Autenticação do painel administrativo (contrato do PR #91, docs/contratos/admin-auth.md).
 *
 *  POST /api/v1/admin/login  { email, senha }  ->  { access_token, token_type, expires_in }
 *  GET  /api/v1/admin/me     Authorization: Bearer <jwt>  ->  { id, nome, email, papel }
 *
 * O JWT dura 30 minutos por padrão, não há refresh token nem rota de logout: "sair" é esquecer o
 * token. A sessão existe apenas em memória e termina ao recarregar a página.
 */
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
let sessaoEmMemoria: Sessao | null = null;

export type Papel = "admin" | "editor";

export type Usuario = {
  id: number;
  nome: string;
  email: string;
  papel: Papel;
};

export type Sessao = {
  token: string;
  /** Instante de expiração, em milissegundos desde 1970 (hora do navegador). */
  expiraEm: number;
  usuario: Usuario;
};

type TokenResposta = {
  access_token: string;
  token_type: string;
  expires_in: number;
};

export type TipoErroLogin = "credenciais" | "validacao" | "indisponivel" | "rede";

/** Falha no login, com mensagem pronta para mostrar ao usuário. */
export class ErroLogin extends Error {
  constructor(
    public tipo: TipoErroLogin,
    message: string,
  ) {
    super(message);
    this.name = "ErroLogin";
  }
}

/** O servidor recusou o token (401): expirou, foi revogado ou o usuário foi desativado. */
export class SessaoInvalida extends Error {
  constructor() {
    super("Sessão inválida ou expirada");
    this.name = "SessaoInvalida";
  }
}

export function urlDaApiAdmin(caminho: string) {
  return `${API_URL}/api/v1${caminho}`;
}

/** Consulta o usuário dono do token. Lança `SessaoInvalida` em 401. */
export async function buscarUsuario(token: string, sinal?: AbortSignal): Promise<Usuario> {
  const resposta = await fetch(urlDaApiAdmin("/admin/me"), {
    headers: { Accept: "application/json", Authorization: `Bearer ${token}` },
    cache: "no-store",
    signal: sinal,
  });
  if (resposta.status === 401) throw new SessaoInvalida();
  if (!resposta.ok) throw new Error(`Falha ao consultar a sessão (${resposta.status})`);
  return (await resposta.json()) as Usuario;
}

/** Faz o login e devolve a sessão completa (token, validade e dados do usuário). */
export async function entrar(email: string, senha: string): Promise<Sessao> {
  let resposta: Response;
  try {
    resposta = await fetch(urlDaApiAdmin("/admin/login"), {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ email, senha }),
      cache: "no-store",
    });
  } catch {
    throw new ErroLogin("rede", "Não foi possível conectar ao servidor. Verifique sua conexão e tente novamente.");
  }

  if (resposta.status === 401) throw new ErroLogin("credenciais", "E-mail ou senha inválidos.");
  if (resposta.status === 429) {
    const segundos = Number(resposta.headers.get("Retry-After"));
    const espera = Number.isFinite(segundos) && segundos > 0 ? `Aguarde ${Math.ceil(segundos)} segundos` : "Aguarde alguns minutos";
    throw new ErroLogin("indisponivel", `Muitas tentativas de acesso. ${espera} e tente novamente.`);
  }
  if (resposta.status === 422) throw new ErroLogin("validacao", "Informe um e-mail e uma senha válidos.");
  if (resposta.status === 503) {
    throw new ErroLogin("indisponivel", "O acesso ao painel está indisponível no momento. Tente novamente mais tarde.");
  }
  if (!resposta.ok) throw new ErroLogin("indisponivel", "Não foi possível entrar agora. Tente novamente em instantes.");

  const { access_token: token, expires_in: expiraEmSegundos } = (await resposta.json()) as TokenResposta;
  try {
    const usuario = await buscarUsuario(token);
    return { token, expiraEm: Date.now() + expiraEmSegundos * 1000, usuario };
  } catch {
    throw new ErroLogin("indisponivel", "Não foi possível validar o acesso. Tente novamente em instantes.");
  }
}

/** Não recupera tokens legados do armazenamento do navegador. */
export function lerSessao(): Sessao | null {
  if (sessaoEmMemoria && Date.now() >= sessaoEmMemoria.expiraEm) limparSessao();
  return sessaoEmMemoria;
}
export function salvarSessao(sessao: Sessao) { sessaoEmMemoria = sessao; }
export function limparSessao() {
  sessaoEmMemoria = null;
  // Migração: apaga qualquer sessão da versão anterior sem importá-la para a memória.
  if (typeof window !== "undefined") {
    for (const nome of ["sessionStorage", "localStorage"] as const) {
      try { window[nome].removeItem("obs-turismo:sessao-admin"); } catch { /* armazenamento restrito */ }
    }
  }
}
