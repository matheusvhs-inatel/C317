export function PageHeading({ eyebrow, title, description }: { eyebrow?: string; title: string; description?: string }) {
  return (
    <div className="mb-6 space-y-2">
      {eyebrow ? <p className="text-xs font-semibold uppercase tracking-wide text-secondary">{eyebrow}</p> : null}
      <h1 className="text-[28px] leading-9 font-bold tracking-tight md:text-4xl md:leading-11">{title}</h1>
      {description ? <p className="max-w-3xl text-base text-on-surface-variant">{description}</p> : null}
    </div>
  );
}

export function EmConstrucao({ issue }: { issue: string }) {
  return (
    <div className="rounded-xl border border-dashed border-outline-variant bg-white p-6 text-sm text-on-surface-variant">
      Conteúdo em construção. Esta tela será implementada na issue {issue}; o layout base já está pronto.
    </div>
  );
}
