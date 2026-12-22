import { Segments } from '@/components/scout/Segments'
import { mode, useMode } from '@/state/mode'

/** Fan or scout: what the pages show, never where you are. */
export function ModeSwitch({ className }: { className?: string }) {
  return (
    <Segments
      label="Mode"
      value={useMode()}
      onChange={mode.set}
      options={[{ value: 'fan', label: 'Fan' }, { value: 'scout', label: 'Scout' }]}
      className={className}
    />
  )
}
