import { useEffect } from 'react'

/** Sets the tab title to "<page>, PL-Dashboard" while the page is shown. */
export function useDocumentTitle(page: string | null) {
  useEffect(() => {
    document.title = page ? `${page}, PL-Dashboard` : 'PL-Dashboard'
    return () => {
      document.title = 'PL-Dashboard'
    }
  }, [page])
}
