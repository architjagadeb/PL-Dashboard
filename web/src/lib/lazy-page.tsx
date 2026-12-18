import { lazy, useState, type ComponentType } from 'react'

type Loader<P> = () => Promise<ComponentType<P>>

/**
 * A route component loaded in its own chunk. Like React.lazy, but with `preload()`: once a page's
 * code is loaded, the next mount renders it at once instead of suspending. Each mount picks one of
 * the two once, so a page never remounts when its code finishes loading.
 */
export function lazyPage<P extends object>(load: Loader<P>) {
  let loaded: ComponentType<P> | null = null
  let pending: Promise<ComponentType<P>> | null = null
  const preload = () => (pending ??= load().then((C) => (loaded = C)))
  const Lazy = lazy(() => preload().then((C) => ({ default: C })))

  function Page(props: P) {
    const [Component] = useState<ComponentType<P>>(() => loaded ?? (Lazy as unknown as ComponentType<P>))
    return <Component {...props} />
  }
  return Object.assign(Page, { preload })
}
