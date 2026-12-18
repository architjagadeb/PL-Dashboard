import { useOutletContext } from 'react-router'
import type { ProfileResponse } from '@/api/types'

/** The profile loaded by PlayerLayout, for its tabs. */
export function useProfile() {
  return useOutletContext<ProfileResponse>()
}
