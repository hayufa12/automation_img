'use client'
import { useRef, useEffect } from 'react'
import type { LogLine } from '@/hooks/useDashboard'

type Props = {
  logLines: LogLine[]
}

export default function LogPanel({ logLines }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const sentinelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const container = containerRef.current
    const sentinel = sentinelRef.current
    if (!container || !sentinel) return

    // Only auto-scroll if user is near the bottom (within 100px)
    const { scrollTop, scrollHeight, clientHeight } = container
    const distanceFromBottom = scrollHeight - scrollTop - clientHeight
    if (distanceFromBottom <= 100) {
      sentinel.scrollIntoView({ block: 'nearest' })
    }
  }, [logLines])

  if (logLines.length === 0) return null

  return (
    <div
      ref={containerRef}
      className="max-h-[60vh] overflow-y-auto bg-terminal-input border border-terminal-border rounded p-4 font-mono text-sm"
    >
      {logLines.map(line => {
        const prefix = line.kind === 'error' ? 'x' : '>'
        const colorClass =
          line.kind === 'error'
            ? 'text-terminal-red'
            : line.kind === 'cancel'
            ? 'text-terminal-amber'
            : 'text-terminal-text'

        return (
          <div key={line.id} className={`${colorClass} whitespace-pre-wrap break-all leading-relaxed`}>
            <span className="text-terminal-dim">[{line.ts}]</span>{' '}
            <span>{prefix}</span>{' '}
            {line.text}
          </div>
        )
      })}
      <div ref={sentinelRef} />
    </div>
  )
}
