import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api } from './client'
import type { DirectoryQuery, LeadersQuery, Position } from './types'

// Clubs, positions and the dataset's meta change at most once a day (the 06:00 update).
export const useReference = () =>
  useQuery({ queryKey: ['reference'], queryFn: api.reference, staleTime: 30 * 60_000 })

export const usePlayers = (query: DirectoryQuery) =>
  useQuery({ queryKey: ['players', query], queryFn: () => api.players(query), placeholderData: keepPreviousData })

export const useLeaders = (query: LeadersQuery) =>
  useQuery({ queryKey: ['leaders', query], queryFn: () => api.leaders(query), placeholderData: keepPreviousData })

export const usePlayer = (id: string) => useQuery({ queryKey: ['player', id], queryFn: () => api.player(id) })

export const useSimilar = (id: string, limit?: number, enabled = true) =>
  useQuery({ queryKey: ['similar', id, limit], queryFn: () => api.similar(id, limit), enabled })

/** Keyed apart from useSimilar, so the validated list and the extended one never mix in the cache. */
export const useSimilarExtended = (id: string, limit?: number, enabled = true) =>
  useQuery({ queryKey: ['similar-extended', id, limit], queryFn: () => api.similarExtended(id, limit), enabled })

export const useNext = (id: string, ageMax: number) =>
  useQuery({ queryKey: ['next', id, ageMax], queryFn: () => api.next(id, ageMax), enabled: id !== '' })

export const useSimilarOptions = () =>
  useQuery({ queryKey: ['similar-options'], queryFn: api.similarOptions, staleTime: 30 * 60_000 })

export const usePercentiles = (id: string) =>
  useQuery({ queryKey: ['percentiles', id], queryFn: () => api.percentiles(id) })

export const useForecast = (id: string) => useQuery({ queryKey: ['forecast', id], queryFn: () => api.forecast(id) })

export const useGameweeks = (id: string) => useQuery({ queryKey: ['gameweeks', id], queryFn: () => api.gameweeks(id) })

export const useTypes = (position: Position) =>
  useQuery({ queryKey: ['types', position], queryFn: () => api.types(position) })

export const useComparison = (ids: string[]) =>
  useQuery({ queryKey: ['comparison', ids], queryFn: () => api.compare(ids), enabled: ids.length >= 2 })

/** The shortlist's players. Keyed by the sorted IDs, so reordering does not refetch. */
export const useLookup = (ids: string[]) =>
  useQuery({
    queryKey: ['lookup', [...ids].sort()],
    queryFn: () => api.lookup(ids),
    enabled: ids.length > 0,
    placeholderData: keepPreviousData,
  })
