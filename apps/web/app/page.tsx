import { PageHeading } from "@/components/PageHeading";
import { Dashboard } from "@/components/dashboard/Dashboard";

export default function PainelPage() {
  return (
    <>
      <PageHeading
        title="Indicadores gerais do turismo"
        description="Consulte os indicadores de Santa Rita do Sapucaí e acompanhe sua evolução ao longo do tempo."
      />
      <Dashboard />
    </>
  );
}
