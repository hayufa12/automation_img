'use client'
import { useDashboard } from '@/hooks/useDashboard'
import RunForm from '@/components/RunForm'
import LogPanel from '@/components/LogPanel'
import PromptReview from '@/components/PromptReview'
import OutputPanel from '@/components/OutputPanel'
import SettingsModal from '@/components/SettingsModal'

export default function Home() {
  const {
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
  } = useDashboard()

  return (
    <main className="max-w-3xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-terminal-green mb-6">Microstock Automation</h1>

      {errorMsg && (
        <div className="text-terminal-red mb-4 p-3 border border-terminal-red rounded">
          {errorMsg}
        </div>
      )}

      <RunForm phase={phase} onSubmit={startRun} />

      {(phase === 'running' || phase === 'awaiting_approval') && (
        <button
          onClick={cancelRun}
          className="mt-4 px-4 py-2 border border-terminal-red text-terminal-red rounded hover:bg-terminal-red hover:text-black transition"
        >
          Cancel Run
        </button>
      )}

      {logLines.length > 0 && (
        <div className="mt-6">
          <LogPanel logLines={logLines} />
        </div>
      )}

      {phase === 'awaiting_approval' && prompts.length > 0 && (
        <div className="mt-6">
          <PromptReview
            prompts={prompts}
            onApprove={approvePrompts}
            onRegenerate={regeneratePrompts}
          />
        </div>
      )}

      {phase === 'complete' && outputFiles.length > 0 && (
        <div className="mt-6">
          <OutputPanel files={outputFiles} runId={runId} />
        </div>
      )}

      <SettingsModal />
    </main>
  )
}
