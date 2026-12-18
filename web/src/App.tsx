import { Route, Routes } from 'react-router'
import { AppShell } from '@/components/layout/AppShell'
import { Home } from '@/pages/Home'
import { NotFound } from '@/pages/NotFound'
import { Placeholder } from '@/pages/Placeholder'
import { Players } from '@/pages/Players'

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Home />} />
        <Route path="players" element={<Players />} />
        <Route path="players/:id" element={<Placeholder title="Player profile" step="3" />} />
        <Route path="players/:id/similar" element={<Placeholder title="Similar players" step="4" />} />
        <Route path="compare" element={<Placeholder title="Compare" step="5" />} />
        <Route path="shortlist" element={<Placeholder title="Shortlist" step="6" />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
