'use client'
import type { PromptItem } from '@/hooks/useDashboard'

type Props = {
  prompts: PromptItem[]
  onApprove: () => void
  onRegenerate: () => void
}

export default function PromptReview({ prompts, onApprove, onRegenerate }: Props) {
  if (prompts.length === 0) return null

  return (
    <div className="bg-terminal-input border border-terminal-border rounded p-4">
      <h2 className="text-terminal-green font-bold text-lg mb-4">Prompt Review</h2>
      <ol className="space-y-0">
        {prompts.map((item, index) => (
          <li
            key={index}
            className="border-b border-terminal-border py-3 last:border-b-0"
          >
            <div className="flex gap-3">
              <span className="text-terminal-dim font-mono shrink-0">{index + 1}.</span>
              <div>
                <div className="font-bold text-terminal-text mb-1">{item.title}</div>
                <div className="text-terminal-dim text-sm leading-relaxed">{item.prompt}</div>
              </div>
            </div>
          </li>
        ))}
      </ol>
      <div className="flex gap-4 mt-6">
        <button
          onClick={onApprove}
          className="bg-terminal-green text-black font-bold px-6 py-2 rounded hover:brightness-110 transition"
        >
          Approve -- start image generation
        </button>
        <button
          onClick={onRegenerate}
          className="bg-transparent border border-terminal-amber text-terminal-amber px-6 py-2 rounded hover:bg-terminal-amber hover:text-black transition"
        >
          Regenerate
        </button>
      </div>
    </div>
  )
}
