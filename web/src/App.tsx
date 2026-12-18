import { Route, Routes } from 'react-router'
import { AppShell } from '@/components/layout/AppShell'
import { Home } from '@/pages/Home'
import { NotFound } from '@/pages/NotFound'
import { Placeholder } from '@/pages/Placeholder'
import { Players } from '@/pages/Players'
import { Compare } from '@/pages/Compare'
import { PlayerLayout } from '@/pages/player/PlayerLayout'
import { SeasonStats } from '@/pages/player/SeasonStats'
import { SimilarPlayers } from '@/pages/player/SimilarPlayers'

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Home />} />
        <Route path="players" element={<Players />} />
        <Route path="players/:id" element={<PlayerLayout />}>
          <Route index element={<SeasonStats />} />
          <Route path="similar" element={<SimilarPlayers />} />
        </Route>
        <Route path="compare" element={<Compare />} />
        <Route path="shortlist" element={<Placeholder title="Shortlist" step="6" />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
