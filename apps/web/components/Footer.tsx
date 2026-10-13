import Link from "next/link";

export function Footer() {
  return (
    <footer className="mt-12 border-t border-outline-variant bg-white pb-[calc(4rem+env(safe-area-inset-bottom))] md:pb-0">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-6 text-sm text-on-surface-variant md:flex-row md:items-start md:justify-between md:px-6">
        <div className="space-y-1">
          <p className="font-semibold text-on-surface">Observatório do Turismo de Santa Rita do Sapucaí</p>
          <p>Projeto C317 do Inatel, em parceria com a SMCELT da Prefeitura.</p>
          <p>
            Dados abertos ·{" "}
            <a
              href="https://creativecommons.org/licenses/by/4.0/deed.pt-br"
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-primary underline underline-offset-2"
            >
              licença CC BY 4.0
            </a>
          </p>
        </div>
        <nav aria-label="Rodapé">
          <ul className="flex flex-wrap gap-x-6 gap-y-1">
            <li>
              <Link href="/metodologia" className="inline-flex min-h-11 items-center hover:underline">
                Metodologia
              </Link>
            </li>
            <li>
              <Link href="/sobre" className="inline-flex min-h-11 items-center hover:underline">
                Sobre o Observatório
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </footer>
  );
}
