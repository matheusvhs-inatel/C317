import type { Metadata, Viewport } from "next";
import { AppShell } from "@/components/AppShell";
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
  themeColor: "#24213f",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>
        <AppShell>{children}</AppShell>
        <ServiceWorkerRegister />
      </body>
    </html>
  );
}
