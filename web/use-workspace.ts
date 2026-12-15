import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, getEventBatch, getRun, getRuns, problem } from './api'
import type { TraceEvent } from './api'
import { isActive, parseRunHash } from './model'
import type { Snapshot } from './model'

type Route = 'auto' | 'investigations' | string

function currentRoute(): Route {
  return parseRunHash(location.hash) ?? (location.hash === '#investigations' ? 'investigations' : 'auto')
}

export function useRoute() {
  const [route, setRoute] = useState(currentRoute)
  useEffect(() => {
    const read = () => setRoute(currentRoute())
    addEventListener('hashchange', read)
    addEventListener('popstate', read)
    return () => {
      removeEventListener('hashchange', read)
      removeEventListener('popstate', read)
    }
  }, [])

  function navigate(target: Route) {
    const hash = target === 'investigations' ? '#investigations' : '#run=' + target
    if (location.hash !== hash) history.pushState(null, '', hash)
    setRoute(target)
  }

  return [route, navigate] as const
}

export function useWorkspace(route: Route, expired: () => void) {
  const [runs, setRuns] = useState<Snapshot[]>([])
  const [loaded, setLoaded] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [refreshError, setRefreshError] = useState('')
  const [direct, setDirect] = useState<Snapshot>()
  const [detailError, setDetailError] = useState('')
  const latestRequest = useRef<AbortController | null>(null)
  const selected = route === 'auto' ? runs[0]?.id : route === 'investigations' ? undefined : route
  const listed = runs.find(run => run.id === selected)
  const selectedRun = listed ?? (direct?.id === selected ? direct : undefined)

  const refresh = useCallback(async (id?: string) => {
    latestRequest.current?.abort()
    const controller = new AbortController()
    latestRequest.current = controller
    const { signal } = controller
    setRefreshing(true)
    try {
      const { runs: recent } = await getRuns(signal)
      if (signal.aborted) return
      setRuns(recent)
      setRefreshError('')
      setLoaded(true)
      if (id && !recent.some(run => run.id === id)) {
        try {
          const run = await getRun(id, signal)
          if (!signal.aborted) {
            setDirect(run)
            setDetailError('')
          }
        } catch (error) {
          if (signal.aborted) return
          if (error instanceof ApiError && error.status === 401) expired()
          else {
            setDirect(current => current?.id === id ? undefined : current)
            setDetailError(problem(error))
          }
        }
      }
    } catch (error) {
      if (signal.aborted) return
      if (error instanceof ApiError && error.status === 401) expired()
      else setRefreshError(problem(error))
    } finally {
      if (!signal.aborted) setRefreshing(false)
    }
  }, [expired])

  useEffect(() => {
    setDetailError('')
    void refresh(route === 'auto' || route === 'investigations' ? undefined : route)
    return () => latestRequest.current?.abort()
  }, [refresh, route])

  const hasActive = runs.some(run => isActive(run.status))
  useEffect(() => {
    if (route !== 'investigations' || !hasActive) return
    const timer = setInterval(() => void refresh(), 4000)
    return () => clearInterval(timer)
  }, [hasActive, refresh, route])

  return { runs, loaded, refreshError, detailError, refreshing, selectedRun, refresh }
}

type FeedState = 'connecting' | 'live' | 'reconnecting' | 'finished' | 'unavailable'
interface Trace {
  id: string
  events: TraceEvent[]
  state: FeedState
}

export function useTrace(id: string | undefined, onProgress: (id: string) => void, expired: () => void) {
  const [trace, setTrace] = useState<Trace>()

  useEffect(() => {
    if (!id) return
    const controller = new AbortController()
    const { signal } = controller
    let cursor: string | null = null
    let events: TraceEvent[] = []
    let timer: ReturnType<typeof setTimeout>
    setTrace({ id, events, state: 'connecting' })

    async function poll(runId: string) {
      try {
        const batch = await getEventBatch(runId, cursor, signal)
        if (signal.aborted) return
        for (const event of batch) {
          cursor = event.cursor
          events = event.type === 'snapshot' ? [event] : [...events, event].slice(-100)
        }
        const latest = events.at(-1)
        const status = latest?.type === 'snapshot' ? latest.snapshot.status : latest?.status
        const finished = status !== undefined && !isActive(status)
        setTrace({ id: runId, events, state: finished ? 'finished' : 'live' })
        if (batch.length) onProgress(runId)
        if (!finished) timer = setTimeout(() => void poll(runId), 1200)
      } catch (error) {
        if (signal.aborted) return
        if (error instanceof ApiError && error.status === 401) {
          expired()
        } else if (error instanceof ApiError && error.status === 404) {
          setTrace({ id: runId, events, state: 'unavailable' })
        } else {
          setTrace({ id: runId, events, state: 'reconnecting' })
          timer = setTimeout(() => void poll(runId), 2400)
        }
      }
    }

    void poll(id)
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [id, onProgress, expired])

  return trace?.id === id ? trace : undefined
}
