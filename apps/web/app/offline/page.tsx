import type { Metadata } from "next";

export const metadata: Metadata = { title: "Sem conexão" };

export default function OfflinePage() {
  return (
    <div className="mx-auto max-w-md py-16 text-center">
      <h1 className="text-2xl font-bold">Você está sem conexão</h1>
      <p className="mt-3 text-on-surface-variant">
        Não foi possível carregar esta página. Verifique sua internet e tente novamente.
      </p>
    </div>
  );
}
