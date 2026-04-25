'use client'
import { useState, useCallback, useRef, useEffect } from 'react'

export type LogLine = {
  id: number
  ts: string
  kind: 'info' | 'error' | 'cancel'
  text: string
  mutable: boolean
}

export type PromptItem = { title: string; prompt: string }
export type OutputFile = { name: string; size: number }
export type Phase = 'idle' | 'running' | 'awaiting_approval' | 'complete' | 'error' | 'cancelled'

export function useDashboard() {
  const [phase, setPhase] = useState<Phase>('idle')
  const [runId, setRunId] = useState<string | null>(null)
  const [logLines, setLogLines] = useState<LogLine[]>([])
  const [prompts, setPrompts] = useState<PromptItem[]>([])
  const [outputFiles, setOutputFiles] = useState<OutputFile[]>([])
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const esRef = useRef<EventSource | null>(null)
  const formDataRef = useRef<{ topic: string; niche: string; notes: string; style: string; elements: string } | null>(null)
  const lineCounter = useRef(0)

  const getTs = () => new Date().toLocaleTimeString('en-GB', { hour12: false })

  const appendLine = useCallback((kind: LogLine['kind'], text: string, mutable = false) => {
    const id = ++lineCounter.current
    const ts = getTs()
    setLogLines(prev => [
      ...prev.map(l => ({ ...l, mutable: false })),
      { id, ts, kind, text, mutable },
    ])
  }, [])

  const fetchOutputs = useCallback(async (id: string) => {
    try {
      const res = await fetch(`/api/run/${id}/outputs`)
      if (res.ok) {
        const data = await res.json()
        setOutputFiles(data.files)
      }
    } catch {
      // silently ignore
    }
  }, [])

  const connectSSE = useCallback((id: string) => {
    const backendUrl = `http://${window.location.hostname}:8000`
    const es = new EventSource(`${backendUrl}/api/run/${id}/stream`)
    esRef.current = es

    es.onmessage = (event: MessageEvent) => {
      const payload = JSON.parse(event.data) as { step: string; message: string; data?: Record<string, unknown> }
      const ts = getTs()

      if (payload.step === 'image_generating') {
        setLogLines(prev => {
          const last = prev[prev.length - 1]
          if (last?.mutable) {
            return [...prev.slice(0, -1), { ...last, text: payload.message, ts }]
          }
          return [...prev, { id: ++lineCounter.current, ts, kind: 'info', text: payload.message, mutable: true }]
        })
      } else if (payload.step === 'prompts_generated') {
        setLogLines(prev => [
          ...prev.map(l => ({ ...l, mutable: false })),
          { id: ++lineCounter.current, ts, kind: 'info', text: `${payload.step} -- ${payload.message}`, mutable: false },
        ])
        const data = payload.data as { prompts?: PromptItem[] }
        if (data?.prompts) {
          setPrompts(data.prompts)
        }
        setPhase('awaiting_approval')
      } else if (payload.step === 'complete') {
        setLogLines(prev => [
          ...prev.map(l => ({ ...l, mutable: false })),
          { id: ++lineCounter.current, ts, kind: 'info', text: `${payload.step} -- ${payload.message}`, mutable: false },
        ])
        setPhase('complete')
        es.close()
        esRef.current = null
        fetchOutputs(id)
      } else if (payload.step === 'error') {
        setLogLines(prev => [
          ...prev.map(l => ({ ...l, mutable: false })),
          { id: ++lineCounter.current, ts, kind: 'error', text: `${payload.step} -- ${payload.message}`, mutable: false },
        ])
      } else if (payload.step === 'cancelled') {
        setLogLines(prev => [
          ...prev.map(l => ({ ...l, mutable: false })),
          { id: ++lineCounter.current, ts, kind: 'cancel', text: `${payload.step} -- ${payload.message}`, mutable: false },
        ])
        setPhase('cancelled')
        es.close()
        esRef.current = null
      } else {
        // research_started, image_complete, and other steps
        setLogLines(prev => [
          ...prev.map(l => ({ ...l, mutable: false })),
          { id: ++lineCounter.current, ts, kind: 'info', text: `${payload.step} -- ${payload.message}`, mutable: false },
        ])
      }
    }

    es.onerror = () => {
      es.close()
      esRef.current = null
      // If the connection drops mid-run, reset so the form is usable again
      setPhase(prev => (prev === 'running' || prev === 'awaiting_approval') ? 'idle' : prev)
    }
  }, [fetchOutputs])

  const startRun = useCallback(async (topic: string, niche: string, notes: string, style: string, elements: string) => {
    formDataRef.current = { topic, niche, notes, style, elements }
    setLogLines([])
    setPrompts([])
    setOutputFiles([])
    setErrorMsg(null)

    try {
      const res = await fetch('/api/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic, niche, notes, style, elements }),
      })

      if (res.status === 409) {
        const data = await res.json()
        setErrorMsg(data.detail || 'A run is already in progress')
        return
      }

      if (!res.ok) {
        setErrorMsg(`Failed to start run: ${res.status}`)
        return
      }

      const data = await res.json()
      const id: string = data.run_id
      setRunId(id)
      setPhase('running')
      connectSSE(id)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to start run')
    }
  }, [connectSSE])

  const approvePrompts = useCallback(async () => {
    if (!runId) return
    try {
      const res = await fetch(`/api/run/${runId}/approve`, { method: 'POST' })
      if (res.ok) {
        setPhase('running')
        setPrompts([])
      }
    } catch {
      // silently ignore
    }
  }, [runId])

  const regeneratePrompts = useCallback(async () => {
    if (!runId) return
    try {
      await fetch(`/api/run/${runId}/cancel`, { method: 'POST' })
    } catch {
      // silently ignore
    }
    if (esRef.current) {
      esRef.current.close()
      esRef.current = null
    }
    setPrompts([])
    setRunId(null)
    setTimeout(() => {
      if (formDataRef.current) {
        const { topic, niche, notes, style, elements } = formDataRef.current
        startRun(topic, niche, notes, style, elements)
      }
    }, 100)
  }, [runId, startRun])

  const cancelRun = useCallback(async () => {
    if (!runId) return
    try {
      await fetch(`/api/run/${runId}/cancel`, { method: 'POST' })
    } catch {
      // silently ignore
    }
  }, [runId])

  useEffect(() => {
    return () => {
      if (esRef.current) {
        esRef.current.close()
        esRef.current = null
      }
    }
  }, [])

  return {
    phase,
    runId,
    logLines,
    prompts,
    outputFiles,
    errorMsg,
    startRun,
    approvePrompts,
    regeneratePrompts,
    cancelRun,
  }
}
