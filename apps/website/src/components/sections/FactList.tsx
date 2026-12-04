/** Two-column ruled list of term / explanation pairs. */
export function FactList({ items, columns = 2 }: { items: { term: string; text: React.ReactNode }[]; columns?: 2 | 3 }) {
  return (
    <dl className={columns === 3 ? "grid gap-x-10 gap-y-10 sm:grid-cols-2 lg:grid-cols-3" : "grid gap-x-10 gap-y-10 sm:grid-cols-2"}>
      {items.map((f) => (
        <div key={f.term} className="border-t border-ink pt-4">
          <dt className="font-mono text-[12px] uppercase tracking-[0.14em] text-ink">{f.term}</dt>
          <dd className="mt-3 text-[15px] leading-relaxed text-ink-soft">{f.text}</dd>
        </div>
      ))}
    </dl>
  );
}
