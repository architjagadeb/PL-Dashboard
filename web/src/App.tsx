import { Suspense, useEffect, type ReactNode } from 'react'
import { Route, Routes } from 'react-router'
import { AppShell } from '@/components/layout/AppShell'
import { PageLoading } from '@/components/scout/states'
import {
  Compare, Forecast, Home, Leaders, Next, NotFound, Percentiles, PlayerIndex, PlayerLayout, PlayerMap, Players, preloadPages, Shortlist,
  SimilarPlayers, Trends,
} from '@/pages/lazy'

/** A page while its code loads: announced once, drawn as a quiet skeleton. */
function Page({ children }: { children: ReactNode }) {
  return <Suspense fallback={<PageLoading />}>{children}</Suspense>
}

export default function App() {
  // After the first page has drawn, fetch the other pages' code in the background, so moving
  // between pages does not wait on the network.
  useEffect(() => {
    const idle = window.requestIdleCallback ?? ((run: () => void) => window.setTimeout(run, 1500))
    idle(() => void preloadPages())
  }, [])

  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<Page><Home /></Page>} />
        <Route path="players" element={<Page><Players /></Page>} />
        <Route path="players/:id" element={<Page><PlayerLayout /></Page>}>
          <Route index element={<Page><PlayerIndex /></Page>} />
          <Route path="percentiles" element={<Page><Percentiles /></Page>} />
          <Route path="trends" element={<Page><Trends /></Page>} />
          <Route path="forecast" element={<Page><Forecast /></Page>} />
          <Route path="similar" element={<Page><SimilarPlayers /></Page>} />
        </Route>
        <Route path="map" element={<Page><PlayerMap /></Page>} />
        <Route path="next" element={<Page><Next /></Page>} />
        <Route path="leaders" element={<Page><Leaders /></Page>} />
        <Route path="compare" element={<Page><Compare /></Page>} />
        <Route path="shortlist" element={<Page><Shortlist /></Page>} />
        <Route path="*" element={<Page><NotFound /></Page>} />
      </Route>
    </Routes>
  )
}
