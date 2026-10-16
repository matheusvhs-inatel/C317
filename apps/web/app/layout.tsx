import type { Metadata, Viewport } from "next";
import { BottomNav } from "@/components/NavLinks";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { ServiceWorkerRegister } from "@/components/ServiceWorkerRegister";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Observatório do Turismo de Santa Rita do Sapucaí",
    template: "%s · Observatório do Turismo SRS",
  },
  description: "Indicadores abertos do turismo de Santa Rita do Sapucaí: séries históricas, relatórios e metodologia.",
  applicationName: "Observatório do Turismo SRS",
  icons: {
    icon: [
      { url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { url: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
    apple: "/icons/apple-touch-icon.png",
  },
  appleWebApp: { capable: true, title: "Observatório SRS", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  themeColor: "#6c5ce0",
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>
        <a
          href="#conteudo"
          className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2"
        >
          Ir para o conteúdo
        </a>
        <Header />
        <main id="conteudo" tabIndex={-1} className="mx-auto min-h-[60dvh] max-w-6xl px-4 pt-6 md:px-6">
          {children}
        </main>
        <Footer />
        <BottomNav />
        <ServiceWorkerRegister />
      </body>
    </html>
  );
}
