import { EmConstrucao, PageHeading } from "@/components/PageHeading";

const CARDS = ["Leitos", "Estabelecimentos", "Empregos", "Visitantes"];

export default function PainelPage() {
  return (
    <>
      <PageHeading
        eyebrow="Painel de inteligência turística municipal"
        title="Indicadores gerais da atividade turística"
        description="Acompanhe os principais números do turismo de Santa Rita do Sapucaí."
      />
      <section aria-label="Resumo" className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
        {CARDS.map((label) => (
          <div key={label} className="rounded-xl border border-outline-variant bg-white p-4">
            <p className="text-sm text-on-surface-variant">{label}</p>
            <p className="mt-2 text-2xl font-bold md:text-3xl">—</p>
          </div>
        ))}
      </section>
      <EmConstrucao issue="#20 (UC01)" />
    </>
  );
}
