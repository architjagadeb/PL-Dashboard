import '@testing-library/jest-dom/vitest'

// jsdom lacks these browser APIs (used by the text-morph component). Test-only stand-ins.
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= ResizeObserverStub as unknown as typeof ResizeObserver
window.matchMedia ??= ((query: string) => ({
  matches: false, media: query, onchange: null,
  addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false,
})) as unknown as typeof window.matchMedia

// Pages are split into chunks (src/App.tsx); load them all first so tests render each page at once.
beforeAll(async () => {
  const { preloadPages } = await import('@/pages/lazy')
  await preloadPages()
})
