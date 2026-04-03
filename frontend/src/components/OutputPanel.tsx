'use client'
import type { OutputFile } from '@/hooks/useDashboard'

type Props = {
  files: OutputFile[]
  runId: string | null
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function OutputPanel({ files, runId }: Props) {
  if (files.length === 0) return null

  return (
    <div className="bg-terminal-input border border-terminal-border rounded p-4">
      <h2 className="text-terminal-green font-bold text-lg mb-4">Output Files</h2>
      <ul className="space-y-2">
        {files.map(file => (
          <li key={file.name} className="flex items-center justify-between gap-4">
            <span className="text-terminal-text font-mono text-sm truncate">{file.name}</span>
            <span className="flex items-center gap-3">
              <span className="text-terminal-dim font-mono text-xs shrink-0">{formatSize(file.size)}</span>
              {runId && file.name.endsWith('.csv') && (
                <a
                  href={`/api/run/${runId}/outputs/${file.name}`}
                  download
                  className="text-terminal-green text-xs hover:underline shrink-0"
                >
                  Download
                </a>
              )}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}
