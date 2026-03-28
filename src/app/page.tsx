'use client'

import { useState } from 'react'
import { ApiKeyModal } from '@/components/ApiKeyModal'
import { ZoomCanvas } from '@/components/ZoomCanvas'
import { useGeminiApiKey } from '@/hooks/useGeminiApiKey'

export default function HomePage() {
  const { apiKey, hasApiKey, isReady, saveApiKey } = useGeminiApiKey()
  const [isModalOpen, setModalOpen] = useState(false)

  if (!isReady) {
    return null
  }

  return (
    <main className="relative h-screen w-screen">
      <ZoomCanvas />

      <div className="absolute left-3 top-3 z-10 flex gap-2">
        <button
          type="button"
          onClick={() => setModalOpen(true)}
          className="rounded border border-zinc-600 bg-black/70 px-3 py-2 text-xs text-zinc-100"
        >
          {hasApiKey ? 'Update Gemini Key' : 'Add Gemini Key'}
        </button>
        <span className="rounded border border-zinc-700 bg-black/60 px-2 py-2 text-xs text-zinc-300">
          {hasApiKey ? 'Key saved locally' : 'No key yet'}
        </span>
      </div>

      <ApiKeyModal
        isOpen={isModalOpen || !hasApiKey}
        initialValue={apiKey}
        onSubmit={(value) => {
          saveApiKey(value)
          setModalOpen(false)
        }}
      />
    </main>
  )
}
