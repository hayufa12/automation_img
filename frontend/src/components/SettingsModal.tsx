'use client'
import { useState, useEffect } from 'react'

export default function SettingsModal() {
  const [isOpen, setIsOpen] = useState(false)
  const [cdpPort, setCdpPort] = useState<number>(9222)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    fetch('/api/settings')
      .then(r => r.json())
      .then(d => setCdpPort(d.cdp_port))
      .catch(() => {})
  }, [])

  const handleSave = async () => {
    setSaving(true)
    try {
      const res = await fetch('/api/settings/cdp-port', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cdp_port: cdpPort }),
      })
      if (res.ok) {
        setIsOpen(false)
      }
    } catch {
      // silently ignore
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <button
        onClick={() => setIsOpen(true)}
        className="fixed top-4 right-4 text-2xl text-terminal-dim hover:text-terminal-text transition"
        title="Settings"
        aria-label="Open settings"
      >
        &#9881;
      </button>

      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70">
          <div className="bg-terminal-input border border-terminal-border rounded p-6 w-80">
            <h2 className="text-terminal-green font-bold text-lg mb-4">Settings</h2>

            <div className="mb-4">
              <label className="block text-terminal-dim text-sm mb-1" htmlFor="cdp-port">
                Chrome Debug Port
              </label>
              <input
                id="cdp-port"
                type="number"
                value={cdpPort}
                onChange={e => setCdpPort(Number(e.target.value))}
                className="w-full bg-terminal-bg border border-terminal-border text-terminal-text rounded px-3 py-2 font-mono focus:outline-none focus:border-terminal-green"
              />
            </div>

            <div className="flex gap-3 justify-end">
              <button
                onClick={() => setIsOpen(false)}
                className="text-terminal-dim px-4 py-2 hover:text-terminal-text transition"
              >
                Cancel
              </button>
              <button
                onClick={handleSave}
                disabled={saving}
                className="bg-terminal-green text-black font-bold px-4 py-2 rounded disabled:opacity-40 hover:brightness-110 transition"
              >
                {saving ? 'Saving...' : 'Save'}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
