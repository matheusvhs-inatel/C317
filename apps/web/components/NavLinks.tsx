"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BookOpen, FileText, LayoutDashboard, LineChart } from "lucide-react";
import { NAV_ITEMS, type NavIcon } from "@/lib/nav";
const ICONS: Record<NavIcon, typeof LayoutDashboard> = { painel: LayoutDashboard, series: LineChart, relatorios: FileText, metodologia: BookOpen };
function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}
export function TopNav() {
  const pathname = usePathname();
  return <nav aria-label="Principal" className="desktop-navigation"><ul>{NAV_ITEMS.map((item) => {
    const Icon = ICONS[item.icon]; const active = isActive(pathname, item.href);
    return <li key={item.href}><Link href={item.href} aria-current={active ? "page" : undefined} className={active ? "navigation-link active" : "navigation-link"}>
      <Icon size={17} strokeWidth={1.8} aria-hidden />{item.label === "Painel" ? "Painel de indicadores" : item.label === "Séries" ? "Séries históricas" : item.label}
    </Link></li>;
  })}</ul></nav>;
}
export function BottomNav() {
  const pathname = usePathname();
  return <nav aria-label="Principal" className="mobile-navigation"><ul>{NAV_ITEMS.map((item) => {
    const Icon = ICONS[item.icon]; const active = isActive(pathname, item.href);
    return <li key={item.href}><Link href={item.href} aria-current={active ? "page" : undefined} className={active ? "active" : undefined}>
      <Icon size={20} strokeWidth={active ? 2.3 : 1.7} aria-hidden />{item.label}
    </Link></li>;
  })}</ul></nav>;
}
