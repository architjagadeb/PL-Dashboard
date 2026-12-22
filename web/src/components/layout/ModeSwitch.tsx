import { Segments } from '@/components/scout/Segments'
import { useChooseMode, useMode } from '@/state/mode'

/** Fan or scout: what the pages show, never where you are. */
export function ModeSwitch({ className }: { className?: string }) {
  return (
    <Segments
      label="Mode"
      value={useMode()}
      onChange={useChooseMode()}
      options={[{ value: 'fan', label: 'Fan' }, { value: 'scout', label: 'Scout' }]}
      className={className}
    />
  )
}
