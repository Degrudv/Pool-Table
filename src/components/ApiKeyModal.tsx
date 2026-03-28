'use client'

import { FormEvent, useEffect, useState } from 'react'

type ApiKeyModalProps = {
  isOpen: boolean
  initialValue: string
  onSubmit: (value: string) => void
}

export function ApiKeyModal({ isOpen, initialValue, onSubmit }: ApiKeyModalProps) {
  const [value, setValue] = useState(initialValue)

  useEffect(() => {
    setValue(initialValue)
  }, [initialValue])

  if (!isOpen) {
    return null
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    onSubmit(value)
  }

  return (
    <div className="fixed inset-0 z-20 flex items-center justify-center bg-black/70 p-4">
      <form onSubmit={handleSubmit} className="w-full max-w-lg rounded border border-zinc-700 bg-zinc-900 p-5">
        <h2 className="mb-2 text-lg font-semibold">Enter Gemini API Key</h2>
        <p className="mb-4 text-sm text-zinc-400">Stored only in your browser localStorage for local development.</p>
        <label className="mb-4 block text-sm">
          <span className="mb-2 block text-zinc-300">Gemini API key</span>
          <input
            type="password"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            className="w-full rounded border border-zinc-600 bg-black px-3 py-2 text-sm outline-none ring-blue-500 focus:ring"
            placeholder="AIza..."
            autoFocus
          />
        </label>
        <div className="flex justify-end gap-2">
          <button
            type="submit"
            className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500"
          >
            Save Key
          </button>
        </div>
      </form>
    </div>
  )
}
