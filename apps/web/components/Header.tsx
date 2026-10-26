import Link from "next/link";
import { ArrowUpRight, ChartNoAxesColumnIncreasing } from "lucide-react";
import { TopNav } from "@/components/NavLinks";

export function Header() {
  return <header className="site-header">
    <div className="institutional-bar"><div className="portal-container institutional-bar-inner">
      <span>Santa Rita do Sapucaí <span className="institutional-state">· Minas Gerais</span></span>
      <Link href="/sobre">Sobre o Observatório <ArrowUpRight size={13} aria-hidden /></Link>
    </div></div>
    <div className="portal-container identity-row">
      <Link href="/" className="site-identity">
        <span className="identity-symbol"><ChartNoAxesColumnIncreasing size={28} strokeWidth={1.6} aria-hidden /></span>
        <span><span className="identity-name">Observatório do Turismo</span><span className="identity-description">Santa Rita do Sapucaí</span></span>
        <span className="sr-only"> — página inicial</span>
      </Link>
      <p className="identity-purpose">Informação pública para<br /><strong>conhecer e planejar o turismo.</strong></p>
    </div>
    <div className="navigation-row"><div className="portal-container"><TopNav /></div></div>
  </header>;
}
