import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export interface Segment<T extends string> {
  value: T
  label: string
  disabled?: boolean
}

/** A small set of either/or choices in one strip; the chosen one carries the red mark. */
export function Segments<T extends string>({ label, options, value, onChange, className }: {
  label: string
  options: Segment<T>[]
  value: T
  onChange: (value: T) => void
  className?: string
}) {
  return (
    <div role="group" aria-label={label} className={cn('flex w-fit bg-muted', className)}>
      {options.map((o) => (
        <Button
          key={o.value}
          size="sm"
          variant="ghost"
          className={o.value === value ? 'text-foreground' : undefined}
          aria-pressed={o.value === value}
          disabled={o.disabled}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </Button>
      ))}
    </div>
  )
}
