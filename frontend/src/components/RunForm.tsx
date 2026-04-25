'use client'
import { useState } from 'react'
import type { Phase } from '@/hooks/useDashboard'

type Props = {
  phase: Phase
  onSubmit: (topic: string, niche: string, notes: string, style: string, elements: string) => void
}

export default function RunForm({ phase, onSubmit }: Props) {
  const [topic, setTopic] = useState('')
  const [niche, setNiche] = useState('')
  const [notes, setNotes] = useState('')
  const [style, setStyle] = useState('')
  const [elements, setElements] = useState('')

  const isDisabled = phase !== 'idle' && phase !== 'complete' && phase !== 'error' && phase !== 'cancelled'

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!isDisabled) {
      onSubmit(topic, niche, notes, style, elements)
    }
  }

  const inputClass =
    'w-full bg-terminal-input border border-terminal-border text-terminal-text rounded px-3 py-2 font-mono focus:outline-none focus:border-terminal-green'

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="topic">
          Topic
        </label>
        <input
          id="topic"
          type="text"
          value={topic}
          onChange={e => setTopic(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. Mountain landscapes at sunset"
          className={inputClass}
          required
        />
      </div>

      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="niche">
          Niche
        </label>
        <input
          id="niche"
          type="text"
          value={niche}
          onChange={e => setNiche(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. Adobe Stock, travel photography"
          className={inputClass}
          required
        />
      </div>

      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="style">
          Photography Style
        </label>
        <input
          id="style"
          type="text"
          value={style}
          onChange={e => setStyle(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. editorial lifestyle, shallow depth of field, rule of thirds"
          className={inputClass}
        />
      </div>

      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="elements">
          Required Elements
        </label>
        <input
          id="elements"
          type="text"
          value={elements}
          onChange={e => setElements(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. bamboo, terracotta pots, airy feel (optional)"
          className={inputClass}
        />
      </div>

      <div>
        <label className="block text-terminal-dim text-sm mb-1" htmlFor="notes">
          Special Requests
        </label>
        <textarea
          id="notes"
          value={notes}
          onChange={e => setNotes(e.target.value)}
          disabled={isDisabled}
          placeholder="e.g. Focus on golden hour lighting, no people"
          rows={3}
          className={inputClass}
        />
      </div>

      <button
        type="submit"
        disabled={isDisabled}
        className="bg-terminal-green text-black font-bold px-6 py-2 rounded disabled:opacity-40 disabled:cursor-not-allowed hover:brightness-110 transition"
      >
        {isDisabled ? 'Running...' : 'Start Run'}
      </button>
    </form>
  )
}
