import { PageHeading } from "@/components/PageHeading";
import { Dashboard } from "@/components/dashboard/Dashboard";

export default function PainelPage() {
  return (
    <>
      <PageHeading
        eyebrow="Painel de inteligência turística municipal"
        title="Indicadores gerais da atividade turística"
        description="Acompanhe os principais números do turismo de Santa Rita do Sapucaí."
      />
      <Dashboard />
    </>
  );
}
