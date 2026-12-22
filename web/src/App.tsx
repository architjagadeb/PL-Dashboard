import { Suspense, useEffect, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Route, Routes } from 'react-router'
import { RequireAccount } from '@/components/account/RequireAccount'
import { AppShell } from '@/components/layout/AppShell'
import { PageLoading } from '@/components/scout/states'
import { accountsOn } from '@/lib/accounts'
import { account, useAccount } from '@/state/account'
import { startShortlistSync } from '@/state/shortlist-sync'
import {
  AccountPage, Compare, Forecast, Home, Leaders, Next, NotFound, Percentiles, PlayerIndex, PlayerLayout, PlayerMap, Players, preloadPages, Shortlist,
  Privacy, ResetPassword, SignIn, SimilarPlayers, Terms, Trends,
} from '@/pages/lazy'

/** A page while its code loads: announced once, drawn as a quiet skeleton. */
function Page({ children }: { children: ReactNode }) {
  return <Suspense fallback={<PageLoading />}>{children}</Suspense>
}

/** The scout data held in memory: dropped when the user signs out. */
const LOCKED_QUERIES = ['types', 'gameweeks', 'forecast']

export default function App() {
  const { status } = useAccount()
  const queries = useQueryClient()
  useEffect(() => {
    account.start()
    return startShortlistSync()
  }, [])
  useEffect(() => {
    if (status === 'out') LOCKED_QUERIES.forEach((key) => queries.removeQueries({ queryKey: [key] }))
  }, [status, queries])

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
          <Route path="percentiles" element={<Page><RequireAccount tab tool="percentiles" does="See how a player ranks among others in their position, statistic by statistic."><Percentiles /></RequireAccount></Page>} />
          <Route path="trends" element={<Page><RequireAccount tab tool="trends" does="See a player’s numbers gameweek by gameweek."><Trends /></RequireAccount></Page>} />
          <Route path="forecast" element={<Page><RequireAccount tab tool="forecasts" does="See a range for what a player may do in the coming gameweeks."><Forecast /></RequireAccount></Page>} />
          <Route path="similar" element={<Page><SimilarPlayers /></Page>} />
        </Route>
        <Route path="map" element={<Page><RequireAccount tool="the player map" does="See every player in a position by two statistics, grouped into types."><PlayerMap /></RequireAccount></Page>} />
        <Route path="next" element={<Page><Next /></Page>} />
        <Route path="leaders" element={<Page><Leaders /></Page>} />
        <Route path="compare" element={<Page><Compare /></Page>} />
        <Route path="shortlist" element={<Page><RequireAccount tool="your shortlist" does="Save players, compare them and export the list. It follows you to any device."><Shortlist /></RequireAccount></Page>} />
        {accountsOn() && (
          <>
            <Route path="sign-in" element={<Page><SignIn /></Page>} />
            <Route path="account" element={<Page><AccountPage /></Page>} />
            <Route path="reset-password" element={<Page><ResetPassword /></Page>} />
            <Route path="privacy" element={<Page><Privacy /></Page>} />
            <Route path="terms" element={<Page><Terms /></Page>} />
          </>
        )}
        <Route path="*" element={<Page><NotFound /></Page>} />
      </Route>
    </Routes>
  )
}
