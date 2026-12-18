export function Placeholder({ title, step }: { title: string; step: string }) {
  return (
    <section aria-labelledby="page-title" className="space-y-2">
      <h1 id="page-title" className="font-heading text-2xl font-semibold tracking-tight">{title}</h1>
      <p className="text-sm text-muted-foreground">Coming in build step {step}.</p>
    </section>
  )
}
