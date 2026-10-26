import Link from "next/link";
import { ArrowUpRight, ChartNoAxesColumnIncreasing } from "lucide-react";
export function Footer() {
  return <footer className="site-footer"><div className="portal-container">
    <div className="footer-main">
      <div className="footer-identity"><ChartNoAxesColumnIncreasing size={26} aria-hidden /><div><p>Observatório do Turismo</p><span>Santa Rita do Sapucaí · Minas Gerais</span></div></div>
      <nav aria-label="Rodapé"><Link href="/metodologia">Metodologia e fontes</Link><Link href="/sobre">Sobre o Observatório</Link><a href="https://creativecommons.org/licenses/by/4.0/deed.pt-br" target="_blank" rel="noopener noreferrer">Licença CC BY 4.0 <ArrowUpRight size={14} aria-hidden /></a></nav>
    </div>
    <div className="footer-bottom"><p>Projeto C317 do Inatel, em parceria com a SMCELT da Prefeitura.</p><span>Dados abertos. Conhecimento compartilhado.</span></div>
  </div></footer>;
}
