'use client'

import { useCallback, useEffect, useState } from 'react'

const STORAGE_KEY = 'gemini_api_key'

export function useGeminiApiKey() {
  const [apiKey, setApiKey] = useState('')
  const [isReady, setIsReady] = useState(false)

  useEffect(() => {
    const saved = window.localStorage.getItem(STORAGE_KEY) ?? ''
    setApiKey(saved)
    setIsReady(true)
  }, [])

  const saveApiKey = useCallback((key: string) => {
    const normalized = key.trim()
    window.localStorage.setItem(STORAGE_KEY, normalized)
    setApiKey(normalized)
  }, [])

  return {
    apiKey,
    isReady,
    saveApiKey,
    hasApiKey: Boolean(apiKey)
  }
}
