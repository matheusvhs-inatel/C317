import Image from "next/image";
import Link from "next/link";
import { TopNav } from "@/components/NavLinks";

export function Header() {
  return <header className="site-header">
    <div className="portal-container identity-row">
      <Link href="/" className="site-identity">
        <Image className="site-logo" src="/brand/observatorio.png" alt="Observatório do Turismo de Santa Rita do Sapucaí" width={840} height={288} sizes="(max-width: 767px) 180px, 210px" preload unoptimized />
        <span className="sr-only"> — página inicial</span>
      </Link>
      <p className="identity-purpose">Informação pública para<br /><strong>conhecer e planejar o turismo.</strong></p>
    </div>
    <div className="navigation-row"><div className="portal-container"><TopNav /></div></div>
  </header>;
}
