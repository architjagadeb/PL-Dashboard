import { ApiError } from '@/api/client'

/** Explains an API error in words; a network error says to start the API. */
export function describeError(error: unknown): { title: string; detail: string } {
  if (error instanceof ApiError) {
    switch (error.code) {
      case 'network_error':
        return { title: 'The local API is not running', detail: 'Start it with `uv run python -m backend.api`, then try again.' }
      case 'no_dataset':
      case 'store_unavailable':
        return { title: 'No data available', detail: error.message }
      case 'player_not_found':
        return { title: 'Player not found', detail: error.message }
      default:
        return { title: 'Something went wrong', detail: error.message }
    }
  }
  return { title: 'Something went wrong', detail: error instanceof Error ? error.message : 'Unknown error.' }
}
