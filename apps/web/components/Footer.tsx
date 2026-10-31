import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, LockKeyhole } from "lucide-react";

const INSTITUTIONAL_BRANDS = [
  { src: "/brand/prefeitura.png", alt: "Prefeitura de Santa Rita do Sapucaí", width: 700, height: 196, sizes: "(max-width: 767px) 100px, 200px", className: "brand-logo logo-prefeitura" },
  { src: "/brand/smcelt.png", alt: "Secretaria Municipal de Cultura, Esporte, Lazer e Turismo", width: 246, height: 360, sizes: "(max-width: 767px) 42px, 71px", className: "brand-logo logo-smcelt" },
  { src: "/brand/comtur.png", alt: "Conselho Municipal de Turismo de Santa Rita do Sapucaí", width: 600, height: 224, sizes: "(max-width: 767px) 92px, 180px", className: "brand-logo logo-comtur" },
  { src: "/brand/circuito-mantiqueira.png", alt: "Circuito Turístico Caminhos da Mantiqueira", width: 319, height: 360, sizes: "(max-width: 767px) 54px, 92px", className: "brand-logo logo-circuito" },
  { src: "/brand/minas-gerais.png", alt: "Minas Gerais", width: 480, height: 124, sizes: "(max-width: 767px) 76px, 140px", className: "brand-logo logo-minas" },
] as const;

export function Footer() {
  return <footer className="site-footer">
    <section className="brand-strip" aria-labelledby="brand-strip-titulo"><div className="portal-container">
      <h2 id="brand-strip-titulo" className="brand-strip-titulo">APOIO:</h2>
      <ul className="brand-strip-list">{INSTITUTIONAL_BRANDS.map((brand) => (
        <li key={brand.src}><Image src={brand.src} alt={brand.alt} width={brand.width} height={brand.height} sizes={brand.sizes} className={brand.className} unoptimized /></li>
      ))}</ul>
    </div></section>
    <div className="site-footer-body"><div className="portal-container">
      <div className="footer-main">
        <div className="footer-identity"><div><p>Observatório do Turismo</p><span>Santa Rita do Sapucaí · Minas Gerais</span></div></div>
        <nav aria-label="Rodapé"><Link href="/metodologia">Metodologia e fontes</Link><Link href="/sobre">Sobre o Observatório</Link><a href="https://creativecommons.org/licenses/by/4.0/deed.pt-br" target="_blank" rel="noopener noreferrer">Licença CC BY 4.0 <ArrowUpRight size={14} aria-hidden /></a><Link href="/admin"><LockKeyhole size={14} aria-hidden />Admin</Link></nav>
      </div>
      <div className="footer-bottom"><p>Projeto C317 do Inatel, em parceria com a SMCELT da Prefeitura.</p><span>Dados abertos. Conhecimento compartilhado.</span></div>
    </div></div>
  </footer>;
}
