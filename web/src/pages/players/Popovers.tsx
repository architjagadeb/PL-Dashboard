import type { ReactNode } from 'react'
import { Popover } from 'radix-ui'
import { ChevronDown, X } from 'lucide-react'
import type { MetricOption } from '@/api/types'
import { MetricSelect } from '@/components/scout/MetricSelect'
import { NumberField } from '@/components/scout/NumberField'
import { Button } from '@/components/ui/button'
import { groupStats } from '@/lib/stat-groups'
import { type DirectoryState, MAX_COLUMNS, MAX_MINIMUMS } from '@/pages/players/params'

type Update = (change: Partial<DirectoryState>) => void

function Panel({ label, title, active, children }: { label: string; title: string; active: boolean; children: ReactNode }) {
  return (
    <Popover.Root>
      <Popover.Trigger asChild>
        <Button variant={active ? 'secondary' : 'outline'}>{label}<ChevronDown aria-hidden /></Button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="start"
          sideOffset={6}
          collisionPadding={16}
          aria-label={title}
          className="z-50 max-h-(--radix-popover-content-available-height) w-80 max-w-[calc(100vw-2rem)] overflow-y-auto rounded-sm border bg-popover p-4 text-popover-foreground motion-safe:data-[state=open]:animate-in motion-safe:data-[state=open]:fade-in motion-safe:data-[state=closed]:animate-out motion-safe:data-[state=closed]:fade-out"
        >
          {children}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}

/** Age, price, minutes and up to three statistic minimums. */
export function RangeFilters({ state, metrics, onChange }: { state: DirectoryState; metrics: MetricOption[]; onChange: Update }) {
  const count = [state.minMinutes, state.ageMin, state.ageMax, state.priceMax].filter((x) => x !== null).length + state.minimums.length
  const free = metrics.filter((m) => !state.minimums.some((x) => x.metric === m.metric_id))
  return (
    <Panel label={count ? `More filters, ${count} set` : 'More filters'} title="More filters" active={count > 0}>
      <div className="space-y-2">
        <NumberField label="Minimum minutes" value={state.minMinutes} max={9999} step={90} onChange={(minMinutes) => onChange({ minMinutes })} />
        <NumberField label="Youngest age" value={state.ageMin} max={99} onChange={(ageMin) => onChange({ ageMin })} />
        <NumberField label="Oldest age" value={state.ageMax} max={99} onChange={(ageMax) => onChange({ ageMax })} />
        <NumberField label="Highest price" unit="£m" value={state.priceMax} max={99} step={0.5} onChange={(priceMax) => onChange({ priceMax })} />
      </div>
      <fieldset className="mt-4 border-t pt-4">
        <legend className="float-left mb-2 w-full text-sm text-muted-foreground">
          At least, {state.basis === 'per_90' ? 'per 90' : 'season total'}
        </legend>
        <div className="clear-both space-y-2">
          {state.minimums.map((m) => {
            const label = metrics.find((x) => x.metric_id === m.metric)?.label ?? m.metric
            return (
              <div key={m.metric} className="flex items-center gap-1">
                <NumberField
                  label={label}
                  value={m.value}
                  step={state.basis === 'per_90' ? 0.1 : 1}
                  onChange={(value) => onChange({
                    minimums: value === null
                      ? state.minimums.filter((x) => x.metric !== m.metric)
                      : state.minimums.map((x) => (x.metric === m.metric ? { ...x, value } : x)),
                  })}
                  className="flex-1"
                />
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove the ${label} minimum`}
                  onClick={() => onChange({ minimums: state.minimums.filter((x) => x.metric !== m.metric) })}
                >
                  <X aria-hidden />
                </Button>
              </div>
            )
          })}
          {state.minimums.length < MAX_MINIMUMS && (
            <MetricSelect
              label="Add a statistic minimum"
              hideLabel
              placeholder="Add a statistic"
              metrics={free}
              value=""
              onChange={(metric) => metric && onChange({ minimums: [...state.minimums, { metric, value: 1 }] })}
            />
          )}
        </div>
      </fieldset>
    </Panel>
  )
}

/** Which statistics the table shows, up to four. */
export function ColumnPicker({ state, metrics, onChange }: { state: DirectoryState; metrics: MetricOption[]; onChange: Update }) {
  const full = state.columns.length >= MAX_COLUMNS
  function toggle(id: string) {
    const on = state.columns.includes(id)
    const columns = on ? state.columns.filter((c) => c !== id) : [...state.columns, id]
    // Hiding the column the list is sorted by goes back to sorting by name.
    onChange({ columns, ...(on && state.sort === id ? { sort: 'name', order: 'asc' as const } : {}) })
  }
  return (
    <Panel label={`Statistics, ${state.columns.length} shown`} title="Statistics shown" active={false}>
      <p className="text-sm text-muted-foreground">Up to {MAX_COLUMNS} columns.</p>
      {groupStats(metrics.filter((m) => m.metric_id !== 'minutes')).map(({ group, items }) => (
        <fieldset key={group.id} className="mt-3">
          <legend className="text-sm font-medium">{group.title}</legend>
          {items.map((m) => {
            const on = state.columns.includes(m.metric_id)
            return (
              <label key={m.metric_id} className="flex min-h-9 cursor-pointer items-center gap-2.5 rounded-sm px-2 text-sm hover:bg-muted has-disabled:cursor-not-allowed has-disabled:text-muted-foreground pointer-coarse:min-h-11">
                <input type="checkbox" checked={on} disabled={!on && full} onChange={() => toggle(m.metric_id)} className="size-4 accent-primary" />
                {m.label}
              </label>
            )
          })}
        </fieldset>
      ))}
    </Panel>
  )
}
