import type { NextConfig } from "next";

// NEXT_PUBLIC_API_URL é fixada no build. Sem ela, o front cairia em localhost:8000 e cada visitante
// chamaria a própria máquina; no build da Vercel (preview ou produção) isso tem de falhar.
if (process.env.VERCEL && !process.env.NEXT_PUBLIC_API_URL) {
  throw new Error("Defina NEXT_PUBLIC_API_URL nas variáveis de ambiente do projeto na Vercel.");
}

const nextConfig: NextConfig = {
  reactStrictMode: true,
  experimental: {
    agentUpgrade: "security",
  },
  async headers() {
    return [
      {
        // O service worker nunca pode ficar preso em cache, senão a atualização do PWA não chega.
        source: "/sw.js",
        headers: [
          { key: "Cache-Control", value: "no-cache, no-store, must-revalidate" },
          { key: "Content-Type", value: "application/javascript; charset=utf-8" },
        ],
      },
    ];
  },
};

export default nextConfig;
