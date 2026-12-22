import { lazyPage } from '@/lib/lazy-page'

// Each page is its own chunk, loaded when its route is first opened. The shell (navbar, search,
// footer) stays in the main bundle so it draws at once.
export const Home = lazyPage(() => import('@/pages/Home').then((m) => m.Home))
export const Players = lazyPage(() => import('@/pages/Players').then((m) => m.Players))
export const PlayerLayout = lazyPage(() => import('@/pages/player/PlayerLayout').then((m) => m.PlayerLayout))
export const PlayerIndex = lazyPage(() => import('@/pages/player/Overview').then((m) => m.PlayerIndex))
export const SimilarPlayers = lazyPage(() => import('@/pages/player/SimilarPlayers').then((m) => m.SimilarPlayers))
export const Percentiles = lazyPage(() => import('@/pages/player/Percentiles').then((m) => m.Percentiles))
export const Forecast = lazyPage(() => import('@/pages/player/Forecast').then((m) => m.Forecast))
export const Trends = lazyPage(() => import('@/pages/player/Trends').then((m) => m.Trends))
export const PlayerMap = lazyPage(() => import('@/pages/Map').then((m) => m.PlayerMap))
export const Next = lazyPage(() => import('@/pages/Next').then((m) => m.Next))
export const Leaders = lazyPage(() => import('@/pages/Leaders').then((m) => m.Leaders))
export const Compare = lazyPage(() => import('@/pages/Compare').then((m) => m.Compare))
export const Shortlist = lazyPage(() => import('@/pages/Shortlist').then((m) => m.Shortlist))
export const SignIn = lazyPage(() => import('@/pages/account/SignIn').then((m) => m.SignIn))
export const AccountPage = lazyPage(() => import('@/pages/account/Account').then((m) => m.AccountPage))
export const ResetPassword = lazyPage(() => import('@/pages/account/Account').then((m) => m.ResetPassword))
export const Privacy = lazyPage(() => import('@/pages/account/Legal').then((m) => m.Privacy))
export const Terms = lazyPage(() => import('@/pages/account/Legal').then((m) => m.Terms))
export const NotFound = lazyPage(() => import('@/pages/NotFound').then((m) => m.NotFound))

const PAGES = [Home, Players, PlayerLayout, PlayerIndex, SimilarPlayers, Percentiles, Forecast, Trends, PlayerMap, Next, Leaders, Compare, Shortlist, NotFound,
  SignIn, AccountPage, ResetPassword, Privacy, Terms]

/** Loads every page's code (tests, and the browser once it is idle). */
export function preloadPages() {
  return Promise.all(PAGES.map((page) => page.preload()))
}

