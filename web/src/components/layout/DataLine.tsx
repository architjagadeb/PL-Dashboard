import { useReference } from '@/api/hooks'
import { formatDate } from '@/lib/format'

/** Which data every screen is showing, from the API's meta. Muted, so page titles lead. */
export function DataLine() {
  const { data, isPending, isError } = useReference()
  let text = ''
  if (isError) text = 'Data status unavailable: the local API could not be reached.'
  else if (!isPending && data) {
    const { latest_final_gameweek: gw, data_as_of: asOf } = data.meta
    text = `${gw ? `Data to gameweek ${gw}, ` : 'Data '}updated ${formatDate(asOf)}`
  }
  return (
    <p className="min-h-5 text-right text-sm text-muted-foreground" aria-live="polite">
      {text}
    </p>
  )
}
