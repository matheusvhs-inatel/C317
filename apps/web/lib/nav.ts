export const NAV_ITEMS = [
  { href: "/", label: "Painel", icon: "painel" },
  { href: "/series", label: "Séries", icon: "series" },
  { href: "/relatorios", label: "Relatórios", icon: "relatorios" },
  { href: "/metodologia", label: "Metodologia", icon: "metodologia" },
] as const;

export type NavIcon = (typeof NAV_ITEMS)[number]["icon"];
