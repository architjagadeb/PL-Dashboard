import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export interface Segment<T extends string> {
  value: T
  label: string
  disabled?: boolean
}

/** A small set of either/or choices in one outline; the chosen one is pressed. */
export function Segments<T extends string>({ label, options, value, onChange, className }: {
  label: string
  options: Segment<T>[]
  value: T
  onChange: (value: T) => void
  className?: string
}) {
  return (
    <div role="group" aria-label={label} className={cn('flex w-fit gap-1 rounded-full border border-input p-0.5', className)}>
      {options.map((o) => (
        <Button
          key={o.value}
          size="sm"
          variant={o.value === value ? 'secondary' : 'ghost'}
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
