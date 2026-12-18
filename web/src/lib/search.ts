export const OPEN_EVENT = 'pl-dashboard:open-search'
export type SearchTarget = 'profile' | 'similar'

/** Focus the navbar search from anywhere; with 'similar', picking a player opens their Similar tab. */
export function openPlayerSearch(target: SearchTarget = 'profile') {
  window.dispatchEvent(new CustomEvent<SearchTarget>(OPEN_EVENT, { detail: target }))
}
