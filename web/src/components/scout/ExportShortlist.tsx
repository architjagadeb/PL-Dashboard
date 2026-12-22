import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Download } from 'lucide-react'
import { api } from '@/api/client'
import type { ProfileResponse } from '@/api/types'
import { Button } from '@/components/ui/button'
import { playersCsv, saveFile } from '@/lib/export'

const AT_ONCE = 6

/** Saves the shortlist as a spreadsheet file. All of it or nothing: a half list would pass for a whole one. */
export function ExportShortlist({ ids }: { ids: string[] }) {
  const client = useQueryClient()
  const [state, setState] = useState<'idle' | 'working' | 'failed'>('idle')

  async function run() {
    setState('working')
    try {
      const profiles: ProfileResponse[] = []
      for (let i = 0; i < ids.length; i += AT_ONCE) {
        profiles.push(...await Promise.all(ids.slice(i, i + AT_ONCE).map((id) =>
          client.fetchQuery({ queryKey: ['player', id], queryFn: () => api.player(id) }))))
      }
      saveFile(playersCsv(profiles), `shortlist-gameweek-${profiles[0].period.to_gameweek ?? 'none'}.csv`, 'text/csv;charset=utf-8')
      setState('idle')
    } catch {
      setState('failed')
    }
  }

  return (
    <div className="flex items-center gap-3">
      <p role="status" className="text-sm text-muted-foreground">{state === 'failed' && 'The export failed. Try again.'}</p>
      <Button variant="outline" disabled={state === 'working' || ids.length === 0} onClick={run}>
        <Download aria-hidden />Export CSV
      </Button>
    </div>
  )
}
