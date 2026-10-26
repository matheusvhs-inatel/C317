export function PageHeading({ title, description }: { eyebrow?: string; title: string; description?: string }) {
  return <div className="page-heading"><h1>{title}</h1>{description ? <p>{description}</p> : null}</div>;
}
export function EmConstrucao({ issue }: { issue: string }) {
  return <div className="empty-state">Conteúdo em construção. Esta tela será implementada na issue {issue}.</div>;
}
