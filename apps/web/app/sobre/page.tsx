import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { PageHeading } from "@/components/PageHeading";
export const metadata: Metadata = { title: "Sobre o Observatório" };
export default function SobrePage() {
  return <>
    <PageHeading title="Sobre o Observatório" description="Informação e transparência para acompanhar o turismo de Santa Rita do Sapucaí." />
    <div className="about-layout">
      <article className="about-prose">
        <h2>Conhecer o município pelos dados</h2>
        <p>O Observatório do Turismo reúne indicadores e relatórios sobre a atividade turística de Santa Rita do Sapucaí. A consulta é aberta a cidadãos, pesquisadores, empreendedores e gestores públicos.</p>
        <p>O portal organiza séries históricas e permite consultar períodos e setores, exportar dados e acessar as fontes e metodologias de cada indicador.</p>
        <h2>Uma parceria acadêmica com o município</h2>
        <p>Esta plataforma é desenvolvida no projeto C317 do Inatel, pelo programa Working Life Connected, em parceria com a Secretaria Municipal de Cultura, Esporte, Lazer e Turismo (SMCELT), no âmbito do edital HEIComp 2026.2.</p>
        <h2>Transparência na interpretação</h2>
        <p>Cada gráfico apresenta a fonte e a data da última atualização. As bases identificadas como simuladas são utilizadas para demonstração e não devem ser interpretadas como estatísticas oficiais do município.</p>
        <p>Os dados podem ser exportados em CSV ou JSON. Consulte a metodologia antes de comparar indicadores com periodicidades ou unidades diferentes.</p>
      </article>
      <nav className="about-links" aria-label="Explore o portal">
        <Link href="/">Consultar indicadores <ArrowRight size={17} aria-hidden /></Link>
        <Link href="/series">Explorar séries históricas <ArrowRight size={17} aria-hidden /></Link>
        <Link href="/relatorios">Acessar relatórios <ArrowRight size={17} aria-hidden /></Link>
        <Link href="/metodologia">Conhecer fontes e metodologia <ArrowRight size={17} aria-hidden /></Link>
      </nav>
    </div>
  </>;
}
